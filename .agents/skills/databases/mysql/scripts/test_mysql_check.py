import unittest
from unittest.mock import patch,MagicMock,Mock
import runtime
import mysql_check
import db_client


class Greeting(unittest.TestCase):
    def probe(self,packet):
        stream = MagicMock()
        stream.__enter__.return_value = stream
        stream.recv.side_effect = [len(packet).to_bytes(4,'little'),packet]
        with patch.object(mysql_check.socket,'create_connection',return_value=stream):
            result = mysql_check.probe('localhost',3306)
        stream.send.assert_not_called()
        stream.sendall.assert_not_called()
        return result

    def test_greeting(self):
        start = b'\x0a8.4.0\x00'+bytes(13)
        self.assertEqual(self.probe(start+b'\x00\x08')[0],'tls')
        self.assertEqual(self.probe(start+b'\x00\x00')[0],'plain')
        self.assertEqual(self.probe(b'http')[0],'protocol')
        code,msg = self.probe(b'\xff\x6a\x04private')
        self.assertIn('1130',msg)
        self.assertNotIn('private',msg)

    def test_closed(self):
        with patch.object(mysql_check.socket,'create_connection',side_effect=ConnectionRefusedError):
            self.assertEqual(mysql_check.probe('localhost',3306)[0],'refused')
        with patch.object(mysql_check.socket,'create_connection') as stream:
            stream.return_value.__enter__.return_value.recv.return_value = b''
            self.assertEqual(mysql_check.probe('localhost',3306)[0],'closed')

    def test_lost_connection(self):
        app = Mock(data={})
        app.ask.side_effect = ['qa.example.com','3306','tester','','dummy']
        error = Exception('reset dummy')
        error.errno = 2055
        with (patch.object(db_client,'Vault'),patch.object(db_client,'receipt'),
              patch.object(db_client.core,'connect',side_effect=error),
              patch.object(mysql_check,'probe',return_value=('closed','closed')),
              patch.object(db_client,'notice') as notice):
            db_client.client(app,'mysql')
            self.assertIn('2055',notice.call_args.args[1])
            self.assertIn('127.0.0.1',notice.call_args.args[1])
            self.assertNotIn('dummy',notice.call_args.args[1])

    def test_verified_handshake(self):
        stream = Mock()
        with patch.object(mysql_check.ssl,'create_default_context') as context:
            result = mysql_check.handshake(stream,'db.example.com','trusted.pem')
            context.assert_called_once_with(cafile='trusted.pem')
            context.return_value.wrap_socket.assert_called_once_with(stream,server_hostname='db.example.com')
            packet = stream.sendall.call_args.args[0]
            self.assertEqual(len(packet),36)
            self.assertEqual(packet[:4],bytes([32,0,0,1]))
            self.assertEqual(result[0],'verified')

    def test_certificate_errors(self):
        for n,expected in ((62,'hostname'),(19,'issuer'),(10,'validity'),(50,'certificate')):
            error = mysql_check.ssl.SSLCertVerificationError()
            error.verify_code = n
            with patch.object(mysql_check.ssl,'create_default_context') as context:
                context.return_value.wrap_socket.side_effect = error
                self.assertEqual(mysql_check.handshake(Mock(),'example.com','')[0],expected)
