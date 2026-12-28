"""One-shot Linux installer for the standalone fixed paper observer. No updates."""
from pathlib import Path
import hashlib
import os
import re
import subprocess
import sys

PINS = {'crosscheck.py': 'd93d9002b1619c317b8c070ce69644a6315bb34c2fd299bd2980ec71b4bb8768', 'feed.py': '1fa161b60c4294bc02fcc6045b92a66e6a2027a3dee61f69692c6bc333a0129b', 'run.py': '45d58f508a5abfcd8222290ac50f037e8aa0bc8a482e3887681eb540e5beff0c', 'study.py': '3cb26518ae2001b9d3bbadc3d2070ade752cbfbdb7f0ca89c55c9854b057a0e3'}
ROOT = Path('/opt/paper-scout')
UNITS = Path('/etc/systemd/system')
NAME = 'paper-scout'
MODES = ('probe','offline-check','collect','report')
TIMERS = [NAME+'-'+x+'.timer' for x in ('collect','report')]


def need(ok,why):
    if not ok:
        raise RuntimeError(why)


def service(mode):
    need(mode in MODES,'mode')
    extra = ('PrivateNetwork=yes\nSystemCallFilter=~@network-io' if mode in ('report','offline-check')
             else 'RestrictAddressFamilies=AF_INET AF_INET6 AF_UNIX')
    directory = 'RuntimeDirectory' if mode in ('probe','offline-check') else 'StateDirectory'
    return f"""[Unit]
Description=Paper research {mode}
[Service]
Type=oneshot
ExecStart=/usr/bin/python3 -I -B -S /opt/paper-scout/lab/run.py {mode}
DynamicUser=yes
User=paper-scout
{directory}=paper-scout
{directory}Mode=0700
UMask=0077
NoNewPrivileges=yes
CapabilityBoundingSet=
PrivateTmp=yes
PrivateDevices=yes
ProtectSystem=strict
ProtectHome=yes
ProtectProc=invisible
ProtectKernelTunables=yes
ProtectKernelModules=yes
ProtectControlGroups=yes
RestrictSUIDSGID=yes
LockPersonality=yes
InaccessiblePaths=-/srv -/var/log -/var/backups -/etc/immortal -/opt/immortal -/var/lib/immortal -/opt/immortal-screen -/var/lib/immortal-screen
CPUQuota=5%
CPUWeight=1
Nice=19
IOSchedulingClass=idle
MemoryHigh=32M
MemoryMax=48M
MemorySwapMax=0
TasksMax=4
LimitFSIZE=33554432
TimeoutStartSec={300 if mode=='report' else 45}
TimeoutStopSec=5
Restart=no
{extra}
"""


def units():
    result={NAME+'-'+m+'.service':service(m) for m in MODES}
    for name,when in zip(TIMERS,('*:00:20','*:05:20')):
        result[name]=f"""[Unit]
Description=Hourly paper research
[Timer]
OnCalendar=*-*-* {when} UTC
AccuracySec=2s
Persistent=false
[Install]
WantedBy=timers.target
"""
    return result


def checked(name,raw):
    need(hashlib.sha256(raw).hexdigest()==PINS[name],'source integrity '+name)
    compile(raw,name,'exec')
    return raw


def fetch(commit):
    from http.client import HTTPSConnection
    need(re.fullmatch('[a-f0-9]{40}',commit),'commit')
    files={}
    for name in PINS:
        conn=HTTPSConnection('raw.githubusercontent.com',timeout=15)
        try:
            conn.request('GET',f'/martr1m/IMMORTAL/{commit}/lab/{name}')
            res=conn.getresponse()
            need(res.status==200,'download '+name)
            files[name]=checked(name,res.read(65537))
        finally:
            conn.close()
    return files


def install(commit,monitor):
    import pwd
    import grp
    import shutil
    import tempfile
    need(os.geteuid()==0 and sys.flags.isolated and sys.version_info[:2]==(3,12),'use isolated Python 3.12 as root')
    need(re.fullmatch('[a-zA-Z0-9_-]+[.]service',monitor),'monitor name')
    os.environ.clear()
    os.environ.update(PATH='/usr/sbin:/usr/bin:/sbin:/bin',LC_ALL='C')
    os.umask(0o022)
    os.chdir('/')
    def ctl(*args):
        return subprocess.check_output(['/usr/bin/systemctl',*args],text=True).strip()
    def baseline():
        need(ctl('is-active',monitor)=='active','monitor inactive')
        pid=int(ctl('show','-p','MainPID','--value',monitor))
        need(pid>0,'monitor pid')
        return pid
    initial=baseline()
    need(Path('/sys/fs/cgroup/cgroup.controllers').is_file(),'cgroup v2 required')
    need(ctl('show','-p','Version','--value').startswith('255'),'expected systemd 255')
    need(subprocess.check_output(['timedatectl','show','-p','NTPSynchronized','--value'],text=True).strip()=='yes','clock')
    need(int(Path('/proc/meminfo').read_text().split('MemAvailable:')[1].split()[0])>=327680 and os.getloadavg()[0]<.5,'busy host')
    need(min(shutil.disk_usage(p).free for p in ('/opt','/var/lib'))>=2**32,'storage')
    for lookup in (pwd.getpwnam,grp.getgrnam):
        try:
            lookup(NAME)
        except KeyError:
            continue
        raise RuntimeError('existing identity')
    definitions=units()
    for path in [ROOT,Path('/var/lib/paper-scout'),Path('/var/lib/private/paper-scout'),
                 *(UNITS/n for n in definitions)]:
        need(not os.path.lexists(path),'existing path '+str(path))
    existing=ctl('list-unit-files','--no-legend','--no-pager')
    need(not any(line.startswith(NAME+'-') for line in existing.splitlines()),'unit exists')
    files=fetch(commit)
    with tempfile.TemporaryDirectory(dir='/run') as temp:
        names=[]
        for n,data in definitions.items():
            f=Path(temp)/n
            f.write_text(data)
            names.append(str(f))
        subprocess.run(['systemd-analyze','verify','--man=no',*names],check=True)
    need(baseline()==initial,'monitor changed')
    created=[]
    try:
        ROOT.mkdir(mode=0o755)
        created.append(ROOT)
        lab=ROOT/'lab'
        lab.mkdir(mode=0o755)
        created.append(lab)
        for path,data in [(lab/n,b) for n,b in files.items()]+[(UNITS/n,v.encode()) for n,v in definitions.items()]:
            with path.open('xb') as f:
                created.append(path)
                f.write(data)
                f.flush()
                os.fsync(f.fileno())
        ctl('daemon-reload')
        for mode in ('offline-check','probe'):
            ctl('start',NAME+'-'+mode+'.service')
            need(baseline()==initial,'monitor changed')
        ctl('enable','--now',*TIMERS)
        for timer in TIMERS:
            need(ctl('is-active',timer)=='active','timer')
        need(baseline()==initial,'monitor changed')
    except BaseException:
        # Never touch pre-existing units, production state, or collected data.
        subprocess.run(['systemctl','disable','--now',*TIMERS],check=False)
        for path in reversed(created):
            path.rmdir() if path in (ROOT,ROOT/'lab') else path.unlink()
        subprocess.run(['systemctl','daemon-reload'],check=False)
        raise
    print('Paper scout active. Public probe OK. Monitor PID unchanged.')
    print(ctl('list-timers','--no-pager',*TIMERS))


if __name__=='__main__':
    install(*sys.argv[1:])
