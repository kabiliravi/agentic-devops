import ssl
import socket
import sys
import unittest
from unittest.mock import Mock,MagicMock,patch
import runtime
import mongo_check as check


class Diagnostics(unittest.TestCase):
    def setUp(self):
        self.sock = MagicMock()
        self.sock.getpeername.return_value = ('192.0.2.1',27017)
        self.context = MagicMock()
        tls = self.context.wrap_socket.return_value.__enter__.return_value
        tls.version.return_value = 'TLSv1.3'
        tls.getpeercert.return_value = {}
        for p in (patch.object(socket,'getaddrinfo',return_value=[(0,0,0,'',('192.0.2.1',27017))]),
                  patch.object(socket,'create_connection',return_value=self.sock),
                  patch.object(ssl,'create_default_context',return_value=self.context)):
            p.start()
            self.addCleanup(p.stop)

    def test_tls_ping_has_no_credentials(self):
        driver = MagicMock()
        with patch.dict(sys.modules,{'pymongo':driver}):
            lines = check.diagnose('db.example.com',27017)
        self.assertIn('MongoDB ping OK',lines[-1])
        self.context.wrap_socket.assert_called_once_with(self.sock,server_hostname='db.example.com')
        opts = driver.MongoClient.call_args.kwargs
        self.assertTrue(opts['tls'])
        self.assertNotIn('password',opts)
        self.assertNotIn('username',opts)

    def test_network(self):
        for exc,reason in [(ConnectionRefusedError(),'refused'),(TimeoutError(),'timeout')]:
            with patch.object(socket,'create_connection',side_effect=exc):
                self.assertIn(reason,check.diagnose('db.example.com',27017)[-1])
        with patch.object(socket,'getaddrinfo',side_effect=socket.gaierror()):
            self.assertIn('DNS failed',check.diagnose('db.example.com',27017)[-1])

    def test_bad_certificate_never_downgrades(self):
        for code,label in [(62,'Name mismatch'),(10,'expired'),(20,'Untrusted issuer')]:
            exc = ssl.SSLCertVerificationError()
            exc.verify_code = code
            self.context.wrap_socket.side_effect = exc
            consent = Mock()
            lines = check.diagnose('db.example.com',27017,allow_plain=consent)
            self.assertIn(label,lines[-1])
            consent.assert_not_called()

    def test_plain_ping_needs_consent(self):
        self.context.wrap_socket.side_effect = ssl.SSLEOFError()
        with patch.object(check,'ping') as ping:
            check.diagnose('db.example.com',27017)
            ping.assert_not_called()
            lines = check.diagnose('db.example.com',27017,allow_plain=lambda:True)
            ping.assert_called_once_with('db.example.com',27017,False,'')
            self.assertIn('Plain MongoDB ping passed',lines[-1])

    def test_login_failure_triggers_diagnostics(self):
        import db_client
        app = Mock(data={})
        app.ask.side_effect = ['db.example.com','27017','user','admin','','','hidden']
        error = type('ServerSelectionTimeoutError',(Exception,),{})('TLS failed')
        with patch.object(db_client,'drivers',return_value=True),patch.object(db_client.core,'connect',side_effect=error), \
             patch.object(db_client,'receipt'),patch.object(check,'check') as diagnose:
            db_client.client(app,'mongodb')
        diagnose.assert_called_once_with(app,'db.example.com',27017,True,'')

    def test_eof_stops_before_password_and_logs_only_codes(self):
        import db_client
        app = Mock(data={})
        app.ask.side_effect = ['db.example.com','27017','user','admin','','']
        self.context.wrap_socket.side_effect = ssl.SSLEOFError()
        with patch.object(db_client,'drivers',return_value=True),patch.object(db_client.core,'connect') as connect, \
             patch.object(db_client,'notice'),patch.object(db_client.run_history,'record') as record:
            db_client.client(app,'mongodb')
        connect.assert_not_called()
        self.assertEqual(record.call_args.args[2],[('dns','passed'),('tcp','passed'),
                          ('tls-peer-closed','failed'),('authentication','skipped')])

    def test_explicit_plain_connection_and_reopen(self):
        import db_client
        app = Mock(data={})
        app.remember.side_effect = app.data.__setitem__
        app.ask.side_effect = ['db.example.com','27017','user','admin','n','y','dummy','y','']
        driver = MagicMock()
        with (patch.dict(sys.modules,{'pymongo':driver}),patch.object(db_client,'drivers',return_value=True),
              patch.object(db_client,'Vault') as vault,patch.object(db_client,'browse'),
              patch.object(db_client,'receipt'),patch.object(db_client,'notice'),
              patch.object(db_client,'key_frame',return_value='ENTER'),patch.object(check,'preflight') as preflight):
            db_client.client(app,'mongodb')
            self.assertTrue(app.data['database_profile']['plain'])
            vault.return_value.read.return_value = ('user','dummy')
            app.ask.reset_mock()
            db_client.client(app,'mongodb')
            app.ask.assert_not_called()
            preflight.assert_not_called()
            self.assertEqual(driver.MongoClient.call_count,2)
            for call in driver.MongoClient.call_args_list:
                self.assertFalse(call.kwargs['tls'])
                self.assertNotIn('tlsCAFile',call.kwargs)

    def test_no_silent_downgrade(self):
        import db_client
        app = Mock(data={})
        app.ask.side_effect = ['db.example.com','27017','user','admin','n','']
        with patch.object(db_client,'drivers',return_value=True), patch.object(db_client.core,'connect') as connect:
            db_client.client(app,'mongodb')
            connect.assert_not_called()
        for host,plain in [('db.example.com',False),('mongodb+srv://db.example.com',True)]:
            with self.assertRaises(ValueError):
                check.profile('mongodb',host,27017,'demo','admin',False,plain=plain)
