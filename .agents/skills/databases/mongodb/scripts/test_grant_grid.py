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
        session.db.admin.command.return_value = {'users':[{'user':'operator','db':'admin','roles':[]}]}
        session.db['admin'].command.side_effect = [
            {'users':[{'roles':[]}]} ,
            {'roles':[dict(role='readWrite',db='sales',isBuiltin=True)]}]
        keys = ['ENTER']*5
        with patch.object(db_client,'key_frame',side_effect=keys):
            db,cmd = g.mongo_change(app,dict(auth='admin',user='operator'),session,'Grant role','admin')
        self.assertEqual(db,'admin')
        session.databases.assert_not_called()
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

    def test_filtered_select_all_clear_does_not_apply_highlight(self):
        app = Mock()
        app.ask.return_value = 'data'
        rows = [('a','one','data',''),('b','two','data',''),('c','three','server','')]
        with patch.object(db_client,'key_frame',side_effect=['A','U','ENTER','/','A','ENTER']),patch.object(db_client,'notice') as notice:
            self.assertEqual(g.choose(app,'test',rows,many=True),['a','b'])
            notice.assert_called_once()

    def test_bulk_across_scopes(self):
        app,session = Mock(),MagicMock()
        app.ask.side_effect = ['y','n','importTeam']
        session.db['admin'].command.return_value = {'users':[{'roles':[]}]}
        with (patch.object(g,'mongo_user',return_value=('demo','admin')),
              patch.object(g,'mongo_roles',return_value=[dict(role='readWrite',db='future')]),
              patch.object(g,'role_source',return_value='future'),
              patch.object(g,'choose',side_effect=['role',[('readWrite','future')],'action','CLUSTER',['serverStatus']])):
            target,commands = g.admin_plan(app,dict(engine='mongodb'),session,'bulk')
        self.assertEqual(target,'demo@admin')
        self.assertEqual(commands[0][1]['privileges'],[{'resource':{'cluster':True},'actions':['serverStatus']}])
        self.assertEqual(commands[1][1]['roles'],[dict(role='readWrite',db='future'),dict(role='importTeam',db='admin')])
        session.databases.assert_not_called()

    def test_super_admin_and_cancellation(self):
        app,session = Mock(),MagicMock()
        c = dict(engine='mongodb',host='localhost',port=27017)
        session.db['admin'].command.return_value = {'users':[{'roles':[]}]}
        with patch.object(g,'mongo_user',return_value=('alice','admin')):
            target,commands = g.admin_plan(app,c,session,'super')
        self.assertEqual(commands,[('admin',{'grantRolesToUser':'alice','roles':[dict(role='root',db='admin')]})])
        session.databases.assert_not_called()
        session.db['admin'].command.reset_mock()
        with patch.object(db_client,'notice'),patch.object(db_client,'receipt'),patch('db_tools.before_change',return_value=False) as backup:
            app.ask.return_value = 'yes'
            g.apply_batch(app,c,session,target,commands,'super')
            backup.assert_not_called()
            app.ask.return_value = 'ADMIN alice@admin'
            g.apply_batch(app,c,session,target,commands,'super')
            backup.assert_not_called()
        session.db['admin'].command.assert_any_call(commands[0][1])

    def test_all_excludes_internal_and_direct_grants(self):
        session = MagicMock()
        session.db['admin'].command.return_value = {'users':[{'roles':[dict(role='backup',db='admin')]}]}
        with (patch.object(g,'mongo_user',return_value=('demo','admin')),
              patch.object(g,'role_source',return_value='admin'),
              patch.object(g,'mongo_roles',return_value=[dict(role=r,db='admin') for r in ('backup','__system','restore')])):
            _,commands = g.admin_plan(Mock(),dict(engine='mongodb'),session,'all')
        self.assertEqual(commands[0][1]['roles'],[dict(role='restore',db='admin')])

    def test_catalog_grant_cluster_and_role_without_database_list(self):
        session,app = MagicMock(),Mock()
        c = dict(engine='mongodb')
        app.ask.return_value = 'serverChecks'
        session.db['admin'].command.return_value = {'users':[{'roles':[]}]}
        with (patch.object(g,'mongo_user',return_value=('demo','admin')),
              patch.object(g,'mongo_roles',return_value=[]),
              patch.object(g,'choose',side_effect=AssertionError)):
            _,commands = g.admin_plan(app,c,session,'catalog',catalog_kind='actions',preset=['serverStatus','listShards'])
            self.assertEqual(commands[0][1]['privileges'],[dict(resource={'cluster':True},actions=['serverStatus','listShards'])])
            _,commands = g.admin_plan(app,c,session,'catalog',catalog_kind='roles',preset=[('read','future')])
            self.assertEqual(commands[0][1]['roles'],[dict(role='read',db='future')])
        session.databases.assert_not_called()
