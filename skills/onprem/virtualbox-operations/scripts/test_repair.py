import tempfile,unittest,ipaddress,socket,getpass,uuid,session
from unittest.mock import patch
import vbox_repair as v
class Trial(unittest.TestCase):
 def test_back_is_distinct_from_boot_service(self):
  with tempfile.TemporaryDirectory() as tmp, patch('builtins.input',side_effect=['B','b']):
   with self.assertRaises(v.nav.Jump) as jump:
    v.action_menu(v.P(tmp))
   self.assertEqual(jump.exception.code,v.nav.PARENT)
   self.assertEqual(v.action_menu(v.P(tmp)),'b')
 def test_missing_trial(self):
  with tempfile.TemporaryDirectory() as tmp:
   folder=v.P(tmp)
   with patch('builtins.input',side_effect=['a','r','']),patch.object(v,'print') as output:
    self.assertEqual(v.action_menu(folder),'')
    self.assertFalse(any(call.args[0].startswith(('a  ','r  ')) for call in output.call_args_list))
   with self.assertRaisesRegex(ValueError,'No pending CPU'):
    v.accept('X',folder,{})
   self.assertFalse(list(folder.iterdir()))
 def test_pending_trial_actions(self):
  with tempfile.TemporaryDirectory() as tmp:
   folder=v.P(tmp)
   (folder/'pending.json').write_text('{"uuid":"X","key":"cpus","new":"2","network":{}}')
   with patch('builtins.input',side_effect=['c','a','KEEP']):
    self.assertEqual(v.action_menu(folder),'a')
    v.accept('X',folder,{'cpus':'2'})
   self.assertEqual(len(list(folder.glob('*.accepted.json'))),1)

 def test_change_and_restore(self):
  with tempfile.TemporaryDirectory() as folder:
   folder=v.P(folder)
   cfg=folder/'sample.vbox'
   cfg.write_text('unit test')
   d=dict(name=socket.gethostname(),CfgFile=str(cfg),cpus='8',nic1='bridged',macaddress1='000000000001',bridgeadapter1='eth0',nictype1='82540EM')
   def modify(cmd,uid,opt,value):
    self.assertEqual(cmd,'modifyvm')
    d[{'--nictype1':'nictype1','--cpus':'cpus'}[opt]]=value
   with patch.object(v,'offline',side_effect=lambda uid:d.copy()),patch.object(v,'info',side_effect=lambda uid:d.copy()),patch.object(v,'vb',side_effect=modify),patch('builtins.input',side_effect=['2','APPLY','APPLY','1','DRIVER','APPLY','APPLY']):
    original=d.copy()
    v.change('X',folder,'c')
    self.assertEqual(d['cpus'],'2')
    with self.assertRaises(ValueError):v.change('X',folder,'n')
    v.change('X',folder,'r')
    self.assertEqual(d,original)
    v.change('X',folder,'n')
    self.assertEqual(d['nictype1'],'virtio')
    v.change('X',folder,'r')
    self.assertEqual(d,original)
 def test_live_block(self):
  for state in ['saved','running','paused']:
   with patch.object(v,'info',return_value={'VMState':state}):
    with self.assertRaises(ValueError):v.offline('X')
 def test_hidden_live(self):
  with patch.object(v,'info',return_value={'VMState':'poweroff','UUID':'X','CfgFile':__file__,'name':socket.gethostname()}),patch.object(v,'vb',return_value=''),patch.object(v.P,'exists',return_value=True),patch.object(v,'read',side_effect=lambda p:'VirtualBoxVM' if str(p).endswith('comm') else socket.gethostname()):
   with self.assertRaisesRegex(ValueError,'active VM process'):v.offline('X')
 def test_guest_code(self):
  def remote(*args,**kwargs):
   compile(kwargs['input'],'probe','exec')
   return v.sp.CompletedProcess([],0,stdout='mock')
  with patch('builtins.input',side_effect=['1',str(ipaddress.IPv4Address(1)),socket.gethostname().split('.')[0],str(ipaddress.IPv4Address(socket.INADDR_LOOPBACK)),getpass.getuser()]),patch.object(v,'run',return_value='via dev eth0 '),patch.object(v.sp,'run',side_effect=remote):
   v.compare(dict(nic1='bridged',bridgeadapter1='eth0',macaddress1='080027112233'))
 def test_templates(self):
  with tempfile.TemporaryDirectory() as tmp:
   root=v.P(tmp)
   disk=root/"test disk.vdi"
   disk.touch()
   uid=str(uuid.uuid4())
   d=dict(name=uid,CfgFile=str(root/"test.vbox"),nic1="bridged",bridgeadapter1="eth0",macaddress1=uuid.uuid4().hex[:12])
   ip=ipaddress.IPv4Address(1)
   loop=ipaddress.IPv4Address(socket.INADDR_LOOPBACK)
   args=[getpass.getuser(),uid,str(ip)+"/24","eth0",str(loop),str(disk),str(ip+1),str(ipaddress.IPv4Address(10<<24|12))+"/24"]
   with patch("builtins.input",side_effect=args):
    profile=session.profile(uid,d,True)
   session.render(profile,root)
   self.assertEqual(len(list(root.rglob("*.sh")))+len(list(root.rglob("*.bash"))),len(list(session.TEMPLATES.rglob("*.in"))))
   self.assertIn(profile["TARGET"],(root/"perform-fix/001-perform-fix.sh").read_text())
   with patch("builtins.input",side_effect=["$(id)"]),self.assertRaises(ValueError):
    session.profile(uid,d,False)
   with patch("builtins.input",side_effect=args[:6]):
    session.render(session.profile(uid,d,False),root)
   self.assertFalse((root/"manual-004/.target").exists())
if __name__=='__main__':unittest.main()
