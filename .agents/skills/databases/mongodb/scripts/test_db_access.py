# SPDX-License-Identifier: GPL-3.0-only
import unittest
from unittest.mock import Mock,patch
import runtime
import db_access as access
import db_client
import db_files


def answers(*values):
    app = Mock()
    app.ask.side_effect = values
    return app


class AccessTests(unittest.TestCase):
    def test_empty_explorer(self):
        with patch.object(db_client,'pick',return_value=('N',None)) as pick:
            self.assertEqual(db_client.explorer(Mock(data={}),'mongodb',True),({},True))
            self.assertEqual(pick.call_args.args[2],[])

    def test_local_only(self):
        options = {'parsed':{'config':'/etc/mongod.conf','net':{'bindIp':'127.0.0.1'}}}
        access.check_native(options)
        options['parsed']['replication'] = {'replSetName':'r'}
        with self.assertRaises(ValueError):
            access.check_native(options)
        options['parsed'].pop('replication')
        options['parsed']['net']['bindIp']='0.0.0.0'
        with self.assertRaises(ValueError):
            access.check_native(options)

    def test_nested_roles(self):
        plan = access.mongo_plan(answers('y','staff','read','sales'),'Grant role','admin')
        self.assertEqual(plan,{'grantRolesToRole':'staff','roles':[{'role':'read','db':'sales'}]})
        revoke = access.mongo_plan(answers('n','dev','read','sales'),'Revoke role','admin')
        self.assertEqual(revoke['revokeRolesFromUser'],'dev')

    def test_scopes(self):
        plan = access.mongo_plan(answers('dev','collection','sales','items','find,insert'),'Grant privileges','admin')
        self.assertEqual(plan['privileges'][0]['resource'],{'db':'sales','collection':'items'})
        q = access.mysql_plan(answers('dev','localhost','SELECT','COLUMN','sales','items','sku','n'),'Grant privileges')
        self.assertEqual(q,"GRANT SELECT ("+access.core.ident('sku')+") ON "+access.core.ident('sales')+'.'+access.core.ident('items')+" TO 'dev'@'localhost'")

    def test_reject_invalid(self):
        with self.assertRaises(ValueError):
            access.mysql_plan(answers("bad'","localhost"),'Create user')
        with self.assertRaises(ValueError):
            access.mysql_plan(answers('dev','localhost','INVALID'),'Grant privileges')
        with self.assertRaises(ValueError):
            access.password(answers('one','two'))

    def test_cancel(self):
        db = Mock()
        with patch.object(db_client,'pick',return_value=('ENTER','Drop user')):
            access.manage(answers('dev','localhost','n'),dict(engine='mysql',host='localhost',port=3306),db,None)
        db.db.cursor.assert_not_called()

    def test_utility(self):
        with patch.object(access.shutil,'which',return_value='mysql_secure_installation'),patch.object(access.subprocess,'run') as run:
            access.secure(answers('n'),'mysql')
            run.assert_not_called()

    def test_sql_import(self):
        session = Mock()
        session.metadata.return_value = [dict(COLUMN_NAME=k,COLUMN_KEY='PRI' if k=='id' else '',EXTRA='') for k in ('id','text')]
        cur = session.db.cursor.return_value
        cur.fetchall.return_value = [(1,)]
        cur.rowcount = 1
        db_files.sql_import(session,'demo','items',[{'id':1,'text':'bound value'},{'text':'new value'}])
        self.assertEqual(cur.execute.call_args_list[1].args[1],('bound value',1))
        self.assertNotIn('bound value',cur.execute.call_args_list[1].args[0])
        session.db.commit.assert_called_once()
        with self.assertRaises(ValueError):
            db_files.sql_import(session,'demo','items',[{'bad':1}])

    def test_native_restart_only_after_verified_login(self):
        import sys
        from unittest.mock import MagicMock
        class Denied(Exception):
            code = 13
        driver = MagicMock()
        command = driver.MongoClient.return_value.__enter__.return_value.admin.command
        info = {'authInfo':{'authenticatedUsers':[{'user':'operator','db':'admin'}],
                            'authenticatedUserRoles':[{'role':'userAdminAnyDatabase','db':'admin'}]}}
        command.side_effect = [{'parsed':{'config':'/etc/mongod.conf','net':{'bindIp':'127.0.0.1'}}},
                               {'pid':42},{'users':[]},{},info,info,Denied()]
        errors = Mock(OperationFailure=Denied,PyMongoError=Denied)
        with (patch.dict(sys.modules,{'pymongo':driver,'pymongo.errors':errors}),
              patch.object(access.sys,'platform','linux'),patch('db_listener.status',return_value='active'),patch.object(access,'Path') as path,
              patch.object(access.subprocess,'check_output',return_value=b'42'),
              patch.object(access.subprocess,'run') as run,patch('os.geteuid',return_value=1000,create=True),
              patch.object(db_client,'drivers',return_value=True),patch.object(db_client,'receipt'),
              patch.object(db_client,'notice')):
            path.return_value.is_symlink.return_value = False
            path.return_value.stat.return_value = Mock(st_uid=0,st_mode=0o644)
            path.return_value.read_bytes.return_value = b'net: {}'
            access.secure(answers('SKIP','operator','y','dummy','dummy','y'),'mongodb')
            self.assertEqual(run.call_count,2)
            self.assertEqual(run.call_args.args[0][-2:],['restart','mongod.service'])
            self.assertNotIn('dummy',str(run.call_args_list))
            self.assertEqual(command.call_count,7)

    def test_anonymous_access(self):
        import sys
        from unittest.mock import MagicMock
        class Denied(Exception):
            code = 13
        driver = MagicMock()
        client = driver.MongoClient.return_value.__enter__.return_value
        errors = Mock(OperationFailure=Denied,ConnectionFailure=OSError)
        with (patch.dict(sys.modules,{'pymongo':driver,'pymongo.errors':errors}),
              patch('db_listener.auth_endpoint',return_value=('127.0.0.1',27017)),
              patch('db_listener.ensure_running',return_value=True),
              patch.object(db_client,'drivers',return_value=True),patch.object(db_client,'receipt'),
              patch.object(db_client,'notice') as notice,patch.object(db_client,'browse') as browse):
            client.list_database_names.return_value = ['demo']
            access.test_anonymous(answers('y'))
            browse.assert_called_once()
            self.assertNotIn('password',driver.MongoClient.call_args.kwargs)
            client.list_database_names.side_effect = Denied()
            access.test_anonymous(answers())
            notice.assert_called_once()
            browse.assert_called_once()

    def test_collection_denial_keeps_browser_open(self):
        class Denied(Exception):
            code = 13
        session = Mock()
        session.databases.return_value = ['admin']
        session.objects.side_effect = Denied()
        session.db.admin.command.return_value = {'authInfo':{'authenticatedUsers':[{'user':'admin','db':'admin'}],
            'authenticatedUserRoles':[{'role':'userAdminAnyDatabase','db':'admin'}]}}
        config = access.core.profile('mongodb','localhost',27017,'admin','admin',False)
        with (patch.object(db_client,'pick',side_effect=[('ENTER','admin'),('I',None),(None,None),(None,None)]) as pick,
              patch.object(db_client,'notice') as notice,patch.object(db_client,'receipt') as log):
            db_client.browse(Mock(),config,'dummy',session)
            self.assertIn('Listing denied',pick.call_args_list[1].kwargs['empty'])
            self.assertIn('userAdminAnyDatabase on admin',notice.call_args.args[1])
            self.assertNotIn('dummy',str(log.call_args_list))
            self.assertEqual(session.databases.call_count,2)

    def test_authorized_names_only(self):
        from unittest.mock import MagicMock
        db = MagicMock()
        db['demo'].list_collection_names.return_value = ['z','a']
        self.assertEqual(access.core.Mongo(db).objects('demo'),['a','z'])
        db['demo'].list_collection_names.assert_called_once_with(authorizedCollections=True,nameOnly=True)


class DataAccess(unittest.TestCase):
    def setUp(self):
        self.c = dict(engine='mongodb',host='127.0.0.1',port=27017,user='admin')
        self.session = Mock()
        self.command = self.session.db.admin.command
        self.info = {'authInfo':dict(authenticatedUsers=[dict(user='admin',db='admin')],
            authenticatedUserRoles=[dict(role='userAdminAnyDatabase',db='admin')])}

    def test_restore_access_only_one_database(self):
        from unittest.mock import MagicMock
        class Denied(Exception):
            code = 13
        client = MagicMock()
        self.session.db = client
        client.admin.command.return_value = self.info
        target = client['demo']
        target.list_collections.side_effect = [Denied(),MagicMock()]
        grant = {'role':'readWrite','db':'demo'}
        client['admin'].command.side_effect = [{},{'users':[{'roles':[grant]}]}]
        with patch.object(db_client,'notice'),patch.object(db_client,'receipt'):
            access.restore_access(answers('demo','GRANT','VERIFIED'),dict(self.c,auth='admin'),self.session)
        self.assertEqual(target.list_collections.call_count,2)
        self.assertEqual(client['admin'].command.call_args_list[0].args[0],
                         {'grantRolesToUser':'admin','roles':[grant]})
        client.drop_database.assert_not_called()

    def test_restore_access_cancellation(self):
        from unittest.mock import MagicMock
        client = MagicMock()
        self.session.db = client
        client.admin.command.return_value = self.info
        with patch.object(db_client,'notice'):
            access.restore_access(answers('demo','GRANT',''),dict(self.c,auth='admin'),self.session)
        client['admin'].command.assert_not_called()

    def test_users_menu_without_browser(self):
        with patch.object(db_client,'client') as login:
            app = Mock()
            db_client.dispatch(app,'mongodb','U')
            login.assert_called_once_with(app,'mongodb',access=True)

    def test_scoped_and_global(self):
        for keys,role,db in [(('d','test','y'),'readWrite','test'),(('a','y'),'readWriteAnyDatabase','admin')]:
            grant = dict(role=role,db=db)
            self.command.side_effect = [self.info,{'ok':1},{'users':[{'roles':[grant]}]}]
            with patch.object(db_client,'receipt'),patch.object(db_client,'notice'):
                access.mongo_data_access(answers(*keys,'SKIP'),self.c,self.session)
            self.assertEqual(self.command.call_args_list[-2].args[0],{'grantRolesToUser':'admin','roles':[grant]})

    def test_cancel_and_remote(self):
        self.command.return_value = self.info
        access.mongo_data_access(answers('d','test','n'),self.c,self.session)
        with self.assertRaises(ValueError):
            access.mongo_data_access(answers(),dict(self.c,host='external.example'),self.session)
        self.command.assert_called_once_with('connectionStatus')
