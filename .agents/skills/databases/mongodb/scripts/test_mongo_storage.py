import unittest
from pathlib import PurePosixPath as Path
from unittest.mock import Mock,patch
import mongo_storage as storage


TEXT = """storage:
  dbPath: /var/lib/mongodb
systemLog:
  destination: file
  path: /var/log/mongodb/mongod.log
net:
  bindIp: 127.0.0.1
  port: 27017
"""


class StorageTests(unittest.TestCase):
    def test_status(self):
        with (patch.object(storage.sys,'platform','linux'),patch.object(storage,'CONF') as conf,
              patch.object(storage.listener,'status',return_value='inactive'),
              patch.object(storage.shutil,'which',return_value='ss'),
              patch.object(storage.subprocess,'run',return_value=Mock(returncode=0,stdout=''))):
            conf.read_text.return_value = TEXT
            report = ' '.join(storage.report())
            self.assertIn('inactive',report)
            self.assertIn('no listener',report)
            self.assertIn('27017',report)

    def test_status_port_shortcut(self):
        import db_client
        app = Mock()
        with patch.object(storage,'report',return_value=['status']) as report, \
             patch.object(db_client,'key_frame',side_effect=['P','Q']), \
             patch.object(storage.listener,'listener') as change:
            storage.status_screen(app)
            change.assert_called_once_with(app,'mongodb',port_only=True)
            self.assertEqual(report.call_count,2)

    def test_port_only(self):
        listener = storage.listener
        result = Mock(returncode=0,stdout='LISTEN 0 4096 0.0.0.0:27017 0.0.0.0:*')
        label = listener.socket_summary(result,27017)
        self.assertIn('0.0.0.0:27017',label)
        self.assertNotIn(':*',label)
        text = TEXT.replace('127.0.0.1','0.0.0.0')+'security:\n  authorization: enabled\n'
        args = listener.edits('mongodb',text,'0.0.0.0',28018,port_only=True)
        self.assertEqual(len(args),2)
        self.assertIn('port: 28018',args[1])
        app = Mock()
        app.ask.side_effect = ['65536','-']
        with patch.object(listener.sys,'platform','linux'),patch.object(listener,'config') as config, \
             patch.object(listener,'status',return_value='active'),patch.object(listener,'Path'), \
             patch.object(listener.subprocess,'run',return_value=result) as run:
            config.return_value.read_text.return_value = text
            config.return_value.stat.return_value = Mock(st_uid=0,st_mode=0o644)
            listener.listener(app,'mongodb',port_only=True)
            run.assert_called_once()
            self.assertEqual(app.ask.call_count,2)

    def test_paths(self):
        with patch.object(storage,'Path',Path),patch.object(Path,'resolve',lambda p:p,create=True):
            args = storage.plan(TEXT,Path('/mnt/data'),Path('/mnt/log/server.log'))
            self.assertEqual(args,['-e','2c\\  dbPath: /mnt/data','-e','5c\\  path: /mnt/log/server.log'])
            for bad in ('relative','/var/lib/mongodb/sub','/mnt/../etc','/mnt/a;bad'):
                with self.assertRaises(ValueError):
                    storage.plan(TEXT,Path(bad),Path('/mnt/log/server.log'))
            with self.assertRaises(ValueError):
                storage.plan(TEXT,Path('/mnt/data'),Path('/mnt/data/server.log'))

    def test_running(self):
        with patch.object(storage.listener,'status',return_value='active'),self.assertRaises(ValueError):
            storage.offline()

    def test_copy_failure(self):
        for missing in (True,False):
            app = Mock()
            app.ask.side_effect = ['/mnt/data','/var/log/mongodb/mongod.log','y']
            def execute(args,**kwargs):
                if '/usr/bin/diff' in args:
                    raise storage.subprocess.CalledProcessError(1,args)
                return Mock(returncode=int(missing and '-s' in args))
            with (patch.object(storage.sys,'platform','linux'),patch.object(storage,'CONF') as conf,
                  patch.object(storage,'Path',Path),patch.object(Path,'resolve',lambda p:p,create=True),
                  patch.object(Path,'exists',return_value=False,create=True),
                  patch.object(Path,'is_symlink',return_value=False,create=True),
                  patch.object(Path,'is_dir',return_value=True,create=True),
                  patch.object(Path,'stat',return_value=Mock(st_uid=0,st_mode=0o755),create=True),
                  patch.object(storage.os,'geteuid',return_value=1000,create=True),
                  patch.object(storage,'offline'),patch.object(storage.shutil,'disk_usage',return_value=Mock(free=200)),
                  patch.object(storage.subprocess,'check_output',side_effect=['mongodb',b'100 data']),
                  patch.object(storage.subprocess,'run',side_effect=execute) as run):
                conf.resolve.return_value = conf
                conf.stat.return_value = Mock(st_uid=0,st_mode=0o644)
                conf.read_text.return_value = TEXT
                with self.assertRaises(ValueError if missing else storage.subprocess.CalledProcessError):
                    storage.relocate(app)
                self.assertNotIn('/usr/bin/sed',str(run.call_args_list))
                if not missing:
                    self.assertIn('/usr/bin/diff',str(run.call_args_list))
