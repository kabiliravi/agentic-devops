# SPDX-License-Identifier: GPL-3.0-only
import unittest
from unittest.mock import patch,Mock
import runtime
import db_listener as listener
import db_access


class ListenerTests(unittest.TestCase):
    mongo = 'net:\n  port: 29001 # port\n  bindIp: 127.0.0.2\nsecurity:\n  authorization: enabled\n'
    sql = '[client]\nport=3306\n[mysqld]\nbind-address = 127.0.0.1\nport=3309\nmysqlx-port=33060\n'

    def test_mongo(self):
        self.assertEqual(listener.endpoint('mongodb',self.mongo),('127.0.0.2',29001))
        args = listener.edits('mongodb',self.mongo,'127.0.0.1,10.1.1.2',27018)
        self.assertEqual(args,['-e','3c\\  bindIp: 127.0.0.1,10.1.1.2','-e','2c\\  port: 27018'])

    def test_sql(self):
        self.assertEqual(listener.endpoint('mysql',self.sql),('127.0.0.1',3309))
        self.assertEqual(listener.edits('mysql',self.sql,'127.0.0.2',3310),
                         ['-e','4c\\bind-address = 127.0.0.2','-e','5c\\port = 3310'])
        self.assertIn('1a\\port = 3310',listener.edits('mysql','[mysqld]\n','127.0.0.1',3310))

    def test_reject(self):
        self.assertEqual(listener.addresses('0.0.0.0'),'0.0.0.0')
        for value in ('0.0.0.0,127.0.0.1','host','::','127.0.0.1\nbad','224.0.0.1'):
            with self.assertRaises(ValueError):
                listener.addresses(value)
        for value in ('0','65536','23;','-1'):
            with self.assertRaises(ValueError):
                listener.port_number(value)
        with self.assertRaises(ValueError):
            listener.settings('mysql',self.sql+'port=1234')
        with self.assertRaises(ValueError):
            listener.settings('mongodb','net:\n  bindIpAll: true\n')

    def test_authentication_custom_port(self):
        with patch.object(listener.sys,'platform','linux'),patch.object(listener,'config') as config:
            config.return_value.read_text.return_value = self.mongo
            self.assertEqual(listener.auth_endpoint('mongodb'),('127.0.0.2',29001))
        opts = {'parsed':{'config':'/etc/mongod.conf','net':{'bindIp':'127.0.0.2','port':29001}}}
        db_access.check_native(opts,'127.0.0.2',29001)
        with self.assertRaises(ValueError):
            db_access.check_native(opts)

    def test_verify_pid(self):
        with patch.object(listener.subprocess,'check_output',side_effect=[b'42','LISTEN 0 50 127.0.0.1:3306 0.0.0.0:* pid=42,fd=2']):
            self.assertTrue(listener.verify('mysql','127.0.0.1',3306,[]))
        with patch.object(listener.subprocess,'check_output',side_effect=[b'42','LISTEN 0 50 127.0.0.1:3306 0.0.0.0:* pid=43,fd=2']):
            self.assertFalse(listener.verify('mysql','127.0.0.1',3306,[]))

    def test_cancel(self):
        app = Mock()
        app.ask.return_value = 'n'
        with (patch.object(listener.sys,'platform','linux'),patch.object(listener,'config') as config,
              patch.object(listener,'status',return_value='active'),patch.object(listener,'Path'),
              patch.object(listener.subprocess,'run') as run):
            config.return_value.read_text.return_value = self.sql
            config.return_value.stat.return_value = Mock(st_uid=0,st_mode=0o644)
            listener.listener(app,'mysql')
            run.assert_called_once()
            self.assertEqual(run.call_args.args[0][0],'/usr/bin/ss')

    def test_stopped_service(self):
        app = Mock()
        app.ask.side_effect = ['n','y']
        with (patch.object(listener.sys,'platform','linux'),patch.object(listener,'config') as config,
              patch.object(listener,'status',side_effect=['inactive','inactive','active']),
              patch('os.geteuid',return_value=1000,create=True),
              patch.object(listener.subprocess,'run') as run):
            config.return_value.read_text.return_value = 'net:\n  bindIp: 127.0.0.1\n'
            self.assertFalse(listener.ensure_running(app,'mongodb'))
            run.assert_not_called()
            self.assertTrue(listener.ensure_running(app,'mongodb'))
            self.assertEqual(run.call_args.args[0][-2:],['start','mongod.service'])

    def test_no_unauthenticated_network_change(self):
        app = Mock()
        app.ask.side_effect = ['y','0.0.0.0','y']
        with (patch.object(listener.sys,'platform','linux'),patch.object(listener,'config') as config,
              patch.object(listener,'status',return_value='inactive'),patch.object(listener,'Path'),
              patch.object(listener.subprocess,'run') as run,patch.object(db_access,'secure') as wizard):
            config.return_value.read_text.return_value = 'net:\n  bindIp: 127.0.0.1\n'
            config.return_value.stat.return_value = Mock(st_uid=0,st_mode=0o644)
            listener.listener(app,'mongodb')
            wizard.assert_called_once_with(app,'mongodb')
            run.assert_called_once()
