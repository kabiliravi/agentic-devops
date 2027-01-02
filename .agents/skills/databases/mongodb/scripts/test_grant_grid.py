# SPDX-License-Identifier: GPL-3.0-only
import unittest
from unittest.mock import MagicMock,Mock,patch
import runtime
import db_grants as g
import db_client
import db_access


class GrantGrid(unittest.TestCase):
    def test_filter_mark_and_detail(self):
        app = Mock()
        app.ask.return_value = 'write'
        rows = [(1,'read','db','read'),(2,'write','db','write'),(3,'admin','cluster','all')]
        with (patch.object(db_client,'key_frame',side_effect=[' ','/','D','G',' ','ENTER']),
              patch.object(db_client,'notice') as notice):
            self.assertEqual(g.choose(app,'roles',rows,many=True,current='current'),[1,2])
            self.assertEqual(notice.call_count,2)

    def test_mongo_user_role(self):
        app,session = Mock(),MagicMock()
        app.ask.return_value = 'sales'
        session.databases.return_value = ['admin']
        session.db['admin'].command.side_effect = [
            {'users':[{'user':'operator','roles':[]}]},
            {'users':[{'roles':[]}]} ,
            {'roles':[dict(role='readWrite',db='sales',isBuiltin=True)]}]
        keys = ['ENTER','ENTER','ENTER','T','ENTER']
        with patch.object(db_client,'key_frame',side_effect=keys):
            db,cmd = g.mongo_change(app,dict(auth='admin',user='operator'),session,'Grant role','admin')
        self.assertEqual(db,'admin')
        self.assertEqual(cmd,dict(grantRolesToUser='operator',roles=[dict(role='readWrite',db='sales')]))

    def test_mongo_revoke_only_assigned(self):
        app,session = Mock(),MagicMock()
        grant = dict(role='read',db='sales')
        session.db['admin'].command.side_effect = [
            {'roles':[dict(role='team',db='admin',isBuiltin=False)]},
            {'roles':[{'roles':[grant]}]}]
        with patch.object(db_client,'key_frame',side_effect=['DOWN','ENTER','ENTER','ENTER','ENTER']):
            _,cmd = g.mongo_change(app,{},session,'Revoke role','admin')
        self.assertEqual(cmd,dict(revokeRolesFromRole='team',roles=[grant]))

    def test_mongo_role_actions(self):
        session = MagicMock()
        with (patch.object(g,'choose',side_effect=['sales',('team','sales'),'COLLECTION','orders',['find','update']]),
              patch.object(g,'mongo_roles',return_value=[])):
            _,cmd = g.mongo_change(Mock(),{},session,'Grant privileges','sales')
        self.assertEqual(cmd,{'grantPrivilegesToRole':'team','privileges':[
            dict(resource=dict(db='sales',collection='orders'),actions=['find','update'])]})

    def test_cancel_never_writes(self):
        with patch.object(db_client,'pick',return_value=('ENTER','Grant role')),patch.object(db_client,'key_frame',return_value='B'):
            session = MagicMock()
            db_access.manage(Mock(),dict(engine='mongodb',host='localhost',auth='admin'),session,None)
            session.db.assert_not_called()
            self.assertFalse(session.db.mock_calls)

    def test_fallback_and_descriptions(self):
        class Denied(Exception):
            code = 13
        session = MagicMock()
        session.db['admin'].command.side_effect = Denied()
        rows = g.role_rows(g.mongo_roles(session,'admin'))
        self.assertTrue(any(row[1]=='backup' and 'Reference' in row[2] for row in rows))
        self.assertTrue(any(row[1]=='readWrite' and 'merge' in row[3] for row in rows))
