#!/usr/bin/env python3
"""Interactive VirtualBox host checks. No password storage or guest changes."""
import os,sys,re,json,subprocess as sp,time,shutil,xml.etree.ElementTree as ET
from lifecycle import lifecycle, offer
import lifecycle as control
from pathlib import Path as P
from datetime import datetime
import navigation as nav
import prompt_defaults as hints
from console_ui import say as print, ask as input, activity, ReportStream
os.umask(0o077)
os.environ['LC_ALL']='C'
base=P(os.environ.get('XDG_STATE_HOME') or P.home()/'.local/state')/'vbox-repair'

def check(ok,msg):
    if not ok: raise ValueError(msg)
def read(path):
    try:return P(path).read_text(errors='replace').strip()
    except OSError:return '?'
def run(*args,timeout=25):
    r=sp.run(args,text=True,stdout=sp.PIPE,stderr=sp.PIPE,timeout=timeout)
    check(r.returncode==0,r.stderr.strip() or 'Command failed: '+args[0])
    return r.stdout
def vb(*a):return control.command(control.VBOX,*a)
def info(uid):
    d={}
    for line in vb('showvminfo',uid,'--machinereadable').splitlines():
        k,sep,v=line.partition('=')
        if sep:d[k.strip('"')]=v.strip('"')
    return d
def select(items, parent=None, default=""):
    check(items,'No entries found. Run as the account which owns the VirtualBox VM.')
    for i,v in enumerate(items,1):print(i,v)
    label = f"Select number [{default}]: " if default else "Select number: "
    n=int((nav.read(label, parent) if parent else input(label)) or default)
    check(1<=n<=len(items),'Invalid selection')
    return n-1
def xmlinfo(path):
    machine=ET.parse(path).find('{*}Machine')
    hw=machine.find('{*}Hardware')
    cpu=hw.find('{*}CPU')
    if cpu is None:cpu=hw.find('.//{*}CPU')
    d={'CfgFile':str(path),'name':machine.get('name'),'cpus':cpu.get('count','1') if cpu is not None else '1','VMState':'offline inventory only'}
    for nic in hw.findall('{*}Network/{*}Adapter'):
        if nic.get('enabled')!='true':continue
        i=str(int(nic.get('slot'))+1)
        bridge=nic.find('{*}BridgedInterface')
        d['nic'+i]='bridged' if bridge is not None else 'other'
        d['bridgeadapter'+i]=bridge.get('name') if bridge is not None else ''
        d['nictype'+i]=nic.get('type','?')
        d['macaddress'+i]=nic.get('MACAddress','?')
    return machine.get('uuid').strip('{}'),d
def slots(d):return sorted(k[3:] for k in d if re.fullmatch('nic[0-9]+',k) and d[k]=='bridged')
def logpath(d):
    return P(d.get('LogFldr') or P(d['CfgFile']).parent/'Logs')/'VBox.log'
def counters(dev):
    check(dev and '/' not in dev and dev not in ('.','..'),'Bad interface name')
    root=P('/sys/class/net')/dev
    keys='rx_packets tx_packets rx_errors tx_errors rx_dropped tx_dropped rx_missed_errors rx_crc_errors'.split()
    return {k:int(v) for k in keys if (v:=read(root/'statistics'/k)).isdigit()}
def procnums():
    return {l.split()[0]:int(l.split()[1]) for l in read('/proc/stat').splitlines() if l.startswith(('ctxt ','intr '))}
def report(d,seconds=5):
    print('VM',d.get('name'),d.get('VMState'),'vCPUs',d.get('cpus'),'provider',d.get('paravirtprovider','see log'))
    print('Model',read('/sys/class/dmi/id/product_name'),'online logical CPUs',os.cpu_count())
    c=read('/proc/cpuinfo').split('\n\n')[0]
    print(next((l for l in c.splitlines() if l.startswith('model name')),'CPU model unavailable'))
    print('CPU flags present:',sorted({'vmx','svm','ept','npt','constant_tsc'} & set(c.split())))
    print('Clocksource',read('/sys/devices/system/clocksource/clocksource0/current_clocksource'))
    lp=logpath(d)
    text=read(lp)
    if text=='?':print('VM log unavailable:',lp)
    for l in text.splitlines():
        if re.search(r'VirtualBox VM [0-9]|HM: Enabled VMX|HM:   EPT |Extended Page Tables + = |Switching TSC mode|Enabled nested paging|Process ID:',l):print(l[:220])
    warnings=[l for l in text.splitlines() if 'Giving up catch-up' in l]
    print('Catch-up warnings in current log:',len(warnings))
    if warnings:print('Latest:',warnings[-1])
    first={}
    for i in slots(d):
        dev=d['bridgeadapter'+i]
        root=P('/sys/class/net')/dev
        print('Bridged slot',i,dev,d.get('nictype'+i),d.get('macaddress'+i),*[read(root/f) for f in ('operstate','speed','duplex')])
        first[dev]=counters(dev)
        print('Host counters',first[dev] or 'unavailable')
    if not first:print('No bridged NIC. VirtIO bridge trial unavailable.')
    a=procnums(); t=time.monotonic()
    with activity("Sampling host counters"):
        time.sleep(seconds)
    b=procnums(); elapsed=time.monotonic()-t
    print('Host-wide rates per second', {k:round((b[k]-a[k])/elapsed) for k in a if k in b})
    for dev,v in first.items():
        w=counters(dev)
        print(dev,'delta over %.1fs'%elapsed,{k:w[k]-v[k] for k in v if k in w})
    print('New catch-up warnings during sample:',read(lp).count('Giving up catch-up')-len(warnings))
    if warnings:print('Timer lag observed. Compare the rate under the same workload after a single change.')
    print('Physical counters cannot exclude guest drops or bridge delays.')
def compare(d):
    import ipaddress
    dev=slots(d)
    check(dev,'Select a bridged VM for this test.')
    slot=dev[select(['NIC '+i+' '+d['bridgeadapter'+i] for i in dev])]
    mac=d['macaddress'+slot].lower().replace(':','')
    check(re.fullmatch('[0-9a-f]{12}',mac),'No valid guest MAC')
    uid = d.get("UUID", "").strip("{}")
    login, address, name = hints.guest_hints(uid, d, slot)
    ip=str(ipaddress.IPv4Address(hints.prompt("Guest IPv4 address for SSH", address)))
    host=hints.prompt("Expected guest short hostname", name)
    check(re.fullmatch('[a-zA-Z0-9][a-zA-Z0-9-]*',host),'Invalid guest hostname')
    loop=ipaddress.IPv4Address(hints.prompt("Guest loopback IPv4 address", hints.get(uid, "loopback") or "127.0.0.1"))
    check(loop.is_loopback,'Local comparison requires a loopback address')
    user=hints.prompt("Guest SSH username", login)
    check(re.fullmatch('[a-zA-Z_][a-zA-Z0-9_.-]*',user),'Invalid user')
    route=run('ip','route','get',ip).strip()
    print(route)
    check(' dev '+d['bridgeadapter'+slot]+' ' in ' '+route+' ','Route uses a different interface. Verify routing.')
    probe="""import socket,time,sys
for _ in range(2):
    t=time.monotonic()
    try:
        with socket.create_connection((sys.argv[1],22),timeout=15) as s:
            connected=time.monotonic()
            s.settimeout(25)
            print('TCP %.3fs'%(connected-t),flush=True)
            data=s.recv(128)
            print('SSH greeting wait %.3fs'%(time.monotonic()-connected) if data.startswith(b'SSH-') else 'No SSH greeting')
    except OSError as e:print('SSH timing error',e)
"""
    remote="""import pathlib,subprocess
p=pathlib.Path('/sys/class/net')
nic=next((x for x in p.iterdir() if (x/'address').read_text().strip().replace(':','')==%r),None)
if not nic:raise SystemExit('Guest MAC mismatch. Verify address.')
print('Matched guest NIC',nic.name,flush=True)
subprocess.run(['ip','-s','link','show',nic.name])
print('virtio_net available:',any(pathlib.Path('/lib/modules',__import__('os').uname().release).rglob('virtio_net.ko*')) or pathlib.Path('/sys/module/virtio_net').exists())
print('Guest loopback')
"""%mac
    print('Host through bridge')
    print(run(sys.executable,'-c',probe,ip,timeout=95))
    print('Sign in to compare guest loopback. SSH uses port 22. No guest sudo required.',flush=True)
    remote="import socket,sys\nif socket.gethostname().split('.')[0] != "+repr(host)+": sys.exit('Guest hostname mismatch')\n"+remote
    remote+=probe+"""
import subprocess
print('Guest timing check. Compare elapsed and CPU seconds for 30 short processes with the host.')
"""
    work="""import time,subprocess,resource
z=resource.getrusage(resource.RUSAGE_CHILDREN)
t=time.monotonic()
for _ in range(30):subprocess.run(['/bin/true'],check=True)
u=resource.getrusage(resource.RUSAGE_CHILDREN)
print('30 process launches: %.3fs elapsed, %.3fs child CPU'%(time.monotonic()-t,u.ru_utime+u.ru_stime-z.ru_utime-z.ru_stime))
"""
    print('Host',run(sys.executable,'-c',work))
    from ssh_identity import login_options
    options=login_options(input("Local SSH login key file (Enter for normal SSH): "))
    r=sp.run(['ssh',*options,'-T','-oStrictHostKeyChecking=yes','-oForwardAgent=no','-oClearAllForwardings=yes','-o','ConnectTimeout=90',user+'@'+ip,'python3 -u - '+str(loop)],input=remote+work,text=True,stdout=sp.PIPE,timeout=240)
    print(r.stdout)
    check(r.returncode==0,'SSH comparison incomplete')
    if uid:
        hints.connected(uid, user+"@"+ip)
        hints.remember((uid, slot), address=ip)
        hints.remember(uid, hostname=host, loopback=str(loop))
    print('If both paths are slow, investigate guest CPU and virtualization first. A bridge-only delay warrants a NIC trial.')
def offline(uid):
    d=info(uid)
    check(d.get('VMState')=='poweroff','Shut down cleanly first. Saved or running VMs cannot be edited.')
    check(uid not in vb('list','runningvms'),'VM is listed as running')
    check(d.get('UUID','').strip('{}')==uid,'VM identity mismatch')
    check(P('/dev/vboxdrv').exists(),'Cannot verify the host VirtualBox driver')
    check(P(d['CfgFile']).is_file(),'VM configuration unavailable')
    log=read(logpath(d))
    pid=re.search(r'Process ID:\s*(\d+)',log)
    for p in P('/proc').glob('[0-9]*'):
        if read(p/'comm') not in ['VirtualBoxVM','VBoxHeadless','VBoxSDL']:continue
        args=read(p/'cmdline')
        check(args!='?' and uid not in args and d['name'] not in args and not(pid and p.name==pid[1]),'Possible active VM process '+p.name+'. Resolve the owner/session discrepancy before editing.')
    return d
def identity(d):
    return {k:v for k,v in d.items() if re.fullmatch(r'(nic|bridgeadapter|macaddress)\d+',k)}
NO_TRIAL = "No pending CPU or NIC trial for this VM under this account. For CPU increases use physical host option 16."

def trial_record(folder):
    try:
        return json.loads((folder/'pending.json').read_text())
    except FileNotFoundError:
        raise ValueError(NO_TRIAL) from None

def change(uid,folder,action,requested=None):
    d=offline(uid)
    pending=folder/'pending.json'
    if action=='r':
        rec=trial_record(folder)
        key=rec['key']; old=rec['new']; new=rec['old']
        check(rec['uuid']==uid and rec['network']==identity(d) and d.get(key)==old,'Configuration changed since trial. Inspect manually.')
    else:
        check(not pending.exists(),'Restore or accept the last trial before changing a second setting.')
        if action=='c':
            key='cpus'; old=d[key]
            check(int(old)>1 and d.get('cpuhotplug','off')!='on','CPU trial needs multiple vCPUs and hotplug off.')
            print('Reducing vCPUs may help scheduling on older hardware but can reduce throughput. Verify guest workload capacity.')
            new=str(requested if requested is not None else int(input('Trial vCPU count (smaller than '+old+'): ')))
            check(1<=int(new)<int(old),'Only reductions are supported.')
        else:
            choices=slots(d)
            i=choices[select(['NIC '+i+' '+d['bridgeadapter'+i] for i in choices])]
            key='nictype'+i; old=d[key]; new='virtio'
            check(old.lower() in ['82540em','82543gc','82545em','am79c970a','am79c973'],'Only supported emulated adapters can be switched.')
            print('VirtIO keeps bridge and MAC. Guest naming or driver changes may break remote access.')
            check(input('After checking guest VirtIO driver support and console access, type DRIVER: ')=='DRIVER','Cancelled')
        rec=dict(uuid=uid,key=key,old=old,new=new,network=identity(d))
    check(key=='cpus' or re.fullmatch('nictype[0-9]+',key),'Unknown setting')
    print('VM:',d['name'],uid,'change',key,old,'->',new)
    check(input('Confirm backup, console access and shutdown. Type APPLY: ')=='APPLY','Cancelled')
    now=offline(uid)
    check(now.get(key)==old and identity(now)==identity(d),'Settings changed, cancelled.')
    dest=folder/(str(time.time_ns())+'.vbox.backup')
    shutil.copyfile(d['CfgFile'],dest)
    print('XML backup (does not include disks):',dest)
    if action!='r':
        with pending.open('x') as file:json.dump(rec,file)
    opt='--cpus' if key=='cpus' else '--nictype'+key[7:]
    try:
        vb('modifyvm',uid,opt,new)
    except (ValueError,sp.TimeoutExpired):
        if action!='r' and info(uid).get(key)==old:pending.unlink()
        raise
    after=info(uid)
    check(after.get(key)==new and identity(after)==identity(d),'Verification failed. Inspect VM settings before boot.')
    if action=='r':pending.rename(folder/(str(time.time_ns())+'.restored.json'))
    print('Verified',key,new,'. Repeat diagnostics under the same workload.')
def accept(uid,folder,d):
    f=folder/'pending.json'
    rec=trial_record(folder)
    check(rec['uuid']==uid and d.get(rec['key'])==rec['new'] and identity(d)==rec['network'],'Current settings do not match trial')
    check(input('Only after testing. Type KEEP to retire one-click rollback: ')=='KEEP','Cancelled')
    f.rename(folder/(str(time.time_ns())+'.accepted.json'))
    print('Trial accepted. Archived record retained.')

def action_menu(folder):
    pending = (folder/'pending.json').is_file()
    if pending:
        print('Pending trial:', (folder/'pending.json').read_text())
    print("1  Host bridge counters, hardware, VirtualBox timing (read only)", icon="📊")
    print("2  Host versus guest SSH greeting, guest MAC and driver checks (Linux guest)", icon="🌐")
    print("3  VM health dashboard (all checks or individual metrics)", icon="📈")
    if pending:
        print("r  Offline rollback of the pending trial", icon="↩️")
        print("a  Keep the tested change and archive its rollback record", icon="✅")
    else:
        print("c  Offline hypervisor trial, reduce vCPU count", icon="🔧")
        print("n  Offline NIC trial, change one bridged adapter to VirtIO", icon="🔗")
    print("g  Guided diagnostics and optional guest service tools", icon="🔍")
    print("s  Request graceful ACPI shutdown and wait (root-owned VM)", icon="🛑")
    print("h  Start this VM headless in the background (root-owned VM)", icon="🟢")
    print("b  Optional Debian startup service after successful testing", icon="🔌")
    print("d  Disable the managed boot service without stopping this VM", icon="🚫")
    print("Enter quits. Run again for each step. No automatic reboot or IP changes.", icon="🚪")
    while True:
        action = nav.read("Action (lowercase b for boot service): ", "physical host", lowercase_b=True).lower()
        if action in ('a', 'r') and not pending:
            print(NO_TRIAL, kind="warn")
        elif action in ('c', 'n') and pending:
            print("Accept or roll back the pending trial first.", kind="warn")
        else:
            return action

def main():
    import socket
    local=socket.gethostname()
    print('Running on',local)
    hints.confirm_host()
    readonly=len(sys.argv)==3 and sys.argv[1]=='--inventory'
    if readonly:
        uid,d=xmlinfo(P(sys.argv[2]).resolve())
    else:
        check(len(sys.argv)==1,'Use no arguments or --inventory /path/to/VM.vbox')
        print('Run as the VM owner. VirtualBox',vb('--version').strip())
        entries=re.findall(r'^"(.*)" \{([0-9a-fA-F-]+)\}$',vb('list','vms'),re.M)
        import pwd
        login = pwd.getpwuid(os.geteuid()).pw_name
        default = hints.vm_index([u for _,u in entries], login)
        uid=entries[select([n+' '+u for n,u in entries], 'physical host', default)][1]
        hints.remember("owner:" + login, vm=uid)
        d=info(uid)
    check(re.fullmatch('[a-fA-F0-9-]{36}',uid),'Invalid UUID')
    folder=base/uid
    folder.mkdir(parents=True,exist_ok=True)
    logfile=folder/(datetime.now().strftime('%Y%m%d-%H%M%S')+'-'+str(os.getpid())+'.log')
    print('Report:',logfile)
    sys.stdout = ReportStream(sys.stdout, logfile)
    print('Selected',d['name'],uid,d['VMState'])
    if readonly:report(d);return
    while True:
        nav.location("Physical host", "11 Diagnostics", d["name"])
        a=action_menu(folder)
        if a != '3':
            break
        from vm_health import run as health_dashboard
        try:
            return health_dashboard(uid,d,logfile)
        except nav.Jump as jump:
            if jump.code != nav.PARENT:
                raise
    if a in ('s','h','b','d'):
        lifecycle(uid,folder,a)
    elif a=='g':
        from session import guided
        guided(uid,d,folder)
    elif a=='1':report(d,15)
    elif a=='2':compare(d)
    elif a in ('c','n','r'):change(uid,folder,a)
    elif a=='a':
        accept(uid,folder,d)
        if os.geteuid()==0:offer(uid,folder)
if __name__=='__main__':
    try:main()
    except (ValueError,OSError,KeyError,sp.TimeoutExpired,sp.CalledProcessError,EOFError,KeyboardInterrupt,ET.ParseError) as e:
        print('Stopped:',e,file=sys.stderr);sys.exit(1)
