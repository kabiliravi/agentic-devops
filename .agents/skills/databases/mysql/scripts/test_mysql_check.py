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
        app.ask.side_effect = ['','qa.example.com','3306','tester','','','dummy']
        error = Exception('reset dummy')
        error.errno = 2055
        with (patch.object(db_client,'Vault'),patch.object(db_client,'receipt'),
              patch.object(db_client.core,'connect',side_effect=error),
              patch.object(mysql_check,'probe',side_effect=[('verified','ok'),('closed','closed')]),
              patch.object(db_client,'notice') as notice):
            with patch.object(db_client,'drivers',return_value=True):
                db_client.client(app,'mysql')
            self.assertIn('2055',notice.call_args.args[1])
            self.assertIn('provider',notice.call_args.args[1])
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

    def test_remote_failure_before_password(self):
        app = Mock(data={})
        app.ask.side_effect = ['','db.example.com','3306','user','','','']
        with patch.object(db_client,'receipt'),patch.object(db_client.core,'connect') as connect,patch.object(
                mysql_check,'probe',return_value=('issuer','untrusted')):
            with patch.object(db_client,'drivers',return_value=True):
                db_client.client(app,'mysql')
            connect.assert_not_called()
            self.assertFalse(any(call.kwargs.get('secret') for call in app.ask.call_args_list))

    def test_correct_endpoint_then_ca(self):
        app = Mock()
        app.ask.side_effect = ['H','db.example.com','3307','C',__file__]
        with patch.object(db_client,'receipt'),patch.object(mysql_check,'probe',side_effect=[
                ('hostname','wrong name'),('issuer','unknown issuer'),('verified','OK')]) as check:
            c = mysql_check.direct(app,'wrong.example','3306','user','')
        check.assert_called_with('db.example.com',3307,__file__,'VERIFY_IDENTITY')
        self.assertTrue(c['tls'])
        self.assertEqual(c['ca'],__file__)


class SSLModes(unittest.TestCase):
    def test_consent(self):
        for answers,expected in [([''],'VERIFY_IDENTITY'),(['r','','x'],None),
                                 (['c','y'],'VERIFY_CA'),(['r','Y'],'REQUIRED')]:
            app = Mock()
            app.ask.side_effect = answers
            self.assertEqual(mysql_check.choose_mode(app),expected)

    def test_saved_mode(self):
        import db_core
        for mode in ('VERIFY_IDENTITY','VERIFY_CA','REQUIRED'):
            c = db_core.profile('mysql','db.example.com',3306,'user','mysql',True,'',mode)
            self.assertEqual(db_core.mysql_mode(db_core.profile(**c)),mode)

    def test_required_blocks_plaintext_before_login(self):
        import db_core
        login = Mock()
        class Driver:
            def __init__(self):
                self._do_handshake()
                login()

            def _do_handshake(self):
                self._client_flags = 0

        modules = {'mysql.connector.connection':Mock(MySQLConnection=Driver),
                   'mysql.connector.constants':Mock(ClientFlag=Mock(SSL=2048))}
        with patch.dict('sys.modules',modules), self.assertRaisesRegex(ValueError,'before authentication'):
            db_core.required_connection()
        login.assert_not_called()


class MariaDB(unittest.TestCase):
    def test_select_and_reopen(self):
        app = Mock(data={})
        app.remember.side_effect = app.data.__setitem__
        app.ask.side_effect = ['a','localhost','3306','alice','n','dummy','n']
        with (patch.object(db_client,'drivers',return_value=True) as drivers,
              patch.object(db_client,'Vault') as vault,patch.object(db_client,'receipt'),
              patch.object(db_client,'browse'),patch.object(db_client.core,'connect') as connect):
            vault.return_value.path.exists.return_value = False
            db_client.client(app,'mysql')
            saved = app.data['database_profile']
            self.assertEqual(saved['server'],'mariadb')
            self.assertIn('mariadb://localhost:3306',next(iter(db_client.connection_rows([saved]))))
            self.assertEqual(vault.call_args.args[1],saved)
            app.ask.side_effect = ['alice','dummy','n']
            vault.return_value.path.exists.return_value = False
            with patch.object(db_client,'key_frame',return_value='ENTER'):
                db_client.client(app,'mysql')
            drivers.assert_called_with(app,'mariadb',True,connecting=True)
            self.assertNotIn('user',saved)
            connect.assert_called_with(dict({k:v for k,v in saved.items() if k!='login_id'},user='alice'),'dummy')

    def test_driver_and_parameter_binding(self):
        import db_core
        config = db_core.profile('mysql','db.example.com',3306,'demo','mysql',True,server='mariadb')
        driver = Mock()
        db = driver.connect.return_value
        cur = db.cursor.return_value
        cur.description = [('TABLE_NAME',)]
        cur.fetchall.return_value = [('orders',)]
        with patch.dict('sys.modules',{'mariadb':driver,'mariadb.constants':Mock()}):
            session = db_core.connect(config,'dummy')
            self.assertTrue(driver.connect.call_args.kwargs['ssl_verify_cert'])
            self.assertEqual(session.objects("a'b"),['orders'])
            self.assertEqual(cur.execute.call_args.args[1],("a'b",))
            db.tls_cipher = None
            with self.assertRaises(ValueError):
                db_core.connect(config,'dummy')
            db.close.assert_called_once()
