# SPDX-License-Identifier: GPL-3.0-only
import unittest
from unittest.mock import MagicMock,Mock,patch
import runtime
import db_grants as g
import db_client


class SQLGrantGrid(unittest.TestCase):
    def test_column_scope(self):
        session = MagicMock()
        session.databases.return_value = ['sales']
        session.objects.return_value = ['orders']
        session.fields.return_value = ['title']
        app = Mock()
        app.ask.return_value = 'n'
        responses = [[('operator','localhost','N')],[],[('GRANT USAGE',)],
                     [('Select','Tables','Read'),('Update','Tables','Modify'),('Shutdown','Admin','Stop')]]
        keys = ['ENTER','DOWN','DOWN','ENTER','ENTER','ENTER','ENTER',' ','DOWN',' ','ENTER']
        with patch.object(g,'query',side_effect=responses),patch.object(db_client,'key_frame',side_effect=keys):
            cmd = g.sql_change(app,{},session,'Grant privileges',None)
        q = chr(96)
        self.assertEqual(cmd,f"GRANT SELECT ({q}title{q}), UPDATE ({q}title{q}) ON {q}sales{q}.{q}orders{q} TO 'operator'@'localhost'")

    def test_mariadb_role(self):
        app = Mock()
        app.ask.side_effect = ['y','n']
        with (patch.object(g,'query',side_effect=[[('demo','localhost','N'),('team','','Y')],[],[],[]]),
              patch.object(db_client,'notice'),patch.object(db_client,'key_frame',side_effect=['ENTER','ENTER'])):
            cmd = g.sql_change(app,dict(server='mariadb'),Mock(),'Grant role',None)
        self.assertEqual(cmd,'GRANT '+g.core.ident('team')+" TO 'demo'@'localhost'")

    def test_mysql_role_host(self):
        app = Mock()
        app.ask.return_value = 'y'
        with (patch.object(g,'query',side_effect=[[('ops','localhost','N')],[('team','%','ops','localhost')],[],[('team','%','ops','localhost')],[]]),
              patch.object(db_client,'notice'),patch.object(db_client,'key_frame',side_effect=['ENTER','ENTER'])):
            cmd = g.sql_change(app,{},Mock(),'Revoke role',None)
        self.assertEqual(cmd,"REVOKE 'team'@'%' FROM 'ops'@'localhost'")

    def test_no_credentials(self):
        with patch.object(g,'query',return_value=[("GRANT USAGE ON *.* TO 'a'@'b' IDENTIFIED BY PASSWORD 'secret'",)]):
            self.assertNotIn('secret',g.grants(None,'CURRENT_USER'))

    def test_catalog_scope_and_invalid_tokens(self):
        with patch.object(g,'query',return_value=[('SELECT','Tables','Read'),('DROP','Tables','Delete'),('BAD; SQL','Server','')]):
            self.assertEqual([r[0] for r in g.privilege_rows(Mock(),'COLUMN')],['SELECT'])
            self.assertNotIn('BAD; SQL',[r[0] for r in g.privilege_rows(Mock(),'GLOBAL')])

    def test_review_cancel(self):
        import db_access
        app,session = Mock(),MagicMock()
        app.ask.return_value = 'n'
        with (patch.object(db_client,'pick',return_value=('ENTER','Grant privileges')),
              patch.object(g,'sql_change',return_value='GRANT SELECT ON demo.* TO operator'),
              patch.object(db_client,'notice')):
            db_access.manage(app,dict(engine='mysql',host='localhost',port=3306),session,None)
        session.db.cursor.assert_not_called()
