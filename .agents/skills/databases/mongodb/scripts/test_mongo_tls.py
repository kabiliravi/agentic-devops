import unittest
from unittest.mock import Mock,patch
import runtime
import db_client
import mongo_tls


class LocalSecurity(unittest.TestCase):
    def test_insertion(self):
        text = 'net:\n  port: 28017\n  bindIp: 127.0.0.1\n'
        edit,port = mongo_tls.insertion(text,'/etc/mongod-loopback-123')
        self.assertEqual(port,28017)
        self.assertIn('mode: requireTLS',edit)
        for bad in (text+'  tls:\n',text.replace('127.0.0.1','0.0.0.0')):
            with self.assertRaises(ValueError):
                mongo_tls.insertion(bad,'/etc/mongod-loopback-123')
        with patch.object(mongo_tls.sys,'platform','linux'),patch.object(mongo_tls,'CONF') as conf:
            conf.read_text.return_value = text+'  tls:\n    CAFile: /etc/mongod-loopback-123/ca.pem\n'
            self.assertTrue(mongo_tls.managed('127.0.0.1',28017)['tls'])
            self.assertFalse(mongo_tls.managed('127.0.0.1',27017))

    def test_retry_with_default_no_tls(self):
        class Rejected(Exception):
            code = 18
        app = Mock(data={})
        app.ask.side_effect = ['127.0.0.1','27017','admin','admin','','wrong','y','operator','admin','replacement']
        with (patch.object(db_client,'Vault'),patch.object(db_client,'receipt'),
              patch.object(db_client,'browse'),patch.dict('os.environ',SKILL_NO_VAULT='1'),
              patch.object(db_client,'local_tls',return_value={}),
              patch.object(db_client.core,'connect',side_effect=[Rejected(),Mock()]) as connect):
            with patch.object(db_client,'drivers',return_value=True):
                db_client.client(app,'mongodb')
            self.assertFalse(connect.call_args.args[0]['tls'])
            self.assertEqual(connect.call_args.args[0]['user'],'operator')
            self.assertNotIn('replacement',str(app.remember.call_args_list))

    def test_auto_tls(self):
        app = Mock(data={})
        app.ask.side_effect = ['localhost','27017','user','admin','dummy']
        with (patch.object(db_client,'Vault'),patch.object(db_client,'receipt'),
              patch.object(db_client,'browse'),patch.dict('os.environ',SKILL_NO_VAULT='1'),
              patch.object(db_client,'local_tls',return_value=dict(tls=True,tlsCAFile=__file__)),
              patch.object(db_client.core,'connect') as connect):
            with patch.object(db_client,'drivers',return_value=True):
                db_client.client(app,'mongodb')
            self.assertTrue(connect.call_args.args[0]['tls'])
            self.assertEqual(connect.call_args.args[0]['ca'],__file__)
