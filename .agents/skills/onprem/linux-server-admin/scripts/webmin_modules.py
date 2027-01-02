# SPDX-License-Identifier: GPL-3.0-only
"""Read module metadata as data only. Webmin enforces access at sign-in."""
from pathlib import Path
from urllib.parse import urlsplit
import http.client
import ipaddress
import re
import ssl

ROOTS = tuple(map(Path, ('/usr/share/webmin','/usr/libexec/webmin','/usr/local/webmin',
                         '/usr/local/lib/webmin','/opt/webmin')))
CONFIG = (Path('/etc/webmin'), Path('/usr/local/etc/webmin'))
SLUG = re.compile(r'[A-Za-z0-9_][A-Za-z0-9_.-]{0,127}')
# Shortcuts for a browser-only client. Never claim these are installed.
GROUPS = {
    'Webmin': 'webmin:Configuration|acl:Webmin users|webminlog:Actions log|servers:Server index|backup-config:Configuration backups|changepass:Passwords|usermin:Usermin',
    'System': 'useradmin:Users and groups|bootup:Boot and shutdown|systemd:Systemd units|proc:Processes|cron:Scheduled jobs|at:One-time jobs|mount:Filesystems|quota:Disk quotas|software:Packages|package-updates:Updates|syslog:System logs|logrotate:Log rotation|fsdump:Filesystem backup|pam:PAM authentication',
    'Servers': 'apache:Apache|nginx:Nginx|bind8:BIND DNS|dhcpd:DHCP|mysql:MySQL and MariaDB|postgresql:PostgreSQL|postfix:Postfix|sendmail:Sendmail|dovecot:Dovecot|sshd:SSH server|samba:Samba|squid:Squid|proftpd:ProFTPD|ldap-server:LDAP server|spam:SpamAssassin',
    'Networking': 'net:Network configuration|firewall:Linux firewall|firewalld:FirewallD|firewall6:IPv6 firewall|fail2ban:Fail2Ban|exports:NFS exports|inetd:Network services|bandwidth:Bandwidth monitoring|tcpwrappers:TCP wrappers',
    'Hardware': 'fdisk:Partitions|lvm:Logical volumes|raid:Linux RAID|smart-status:SMART drives|time:System time|grub:Boot loader|lpadmin:Printers|iscsi-client:iSCSI client',
    'Tools': 'filemin:File manager|upload:Upload and download|status:System and server status|shell:Command shell|custom:Custom commands|phpini:PHP configuration|htaccess-htpasswd:Protected directories|tunnel:HTTP tunnel',
    'Cluster': 'cluster-webmin:Webmin servers|cluster-useradmin:Users and groups|cluster-software:Packages|cluster-cron:Scheduled jobs|cluster-shell:Commands|cluster-copy:File distribution|cluster-passwd:Password changes',
}


def shortcuts():
    return sorted((group, label, code) for group, items in GROUPS.items()
                  for code,label in (pair.split(':',1) for pair in items.split('|')))


def fields(path):
    try:
        if path.is_symlink() or not path.is_file():
            return {}
        with path.open('rb') as stream:
            lines = stream.read(65536).decode('utf8','replace').splitlines()
    except OSError:
        return {}
    return {k:v.strip()[:160] for line in lines for k,sep,v in [line.partition('=')]
            if sep and k in ('desc','category','port','ssl','root') and v.isprintable()}


def installed(root):
    rows = []
    if not root.is_absolute() or not root.is_dir():
        return rows
    for child in root.iterdir():
        if not SLUG.fullmatch(child.name) or child.is_symlink():
            continue
        info = fields(child/'module.info')
        if info:
            rows.append((info.get('category') or 'Other',info.get('desc') or child.name,child.name))
    return sorted(rows)


def endpoint(raw):
    if not re.fullmatch(r'https://[A-Za-z0-9:.\[\]-]+(?:/[a-zA-Z0-9._~-]+)*/?',raw):
        raise ValueError('Use https://host:10000 or an HTTPS proxy prefix without credentials or query.')
    parsed = urlsplit(raw)
    host = parsed.hostname
    if not host or parsed.port==0 or parsed.netloc.endswith(':') or any(
            part in ('.','..') for part in parsed.path.split('/')):
        raise ValueError('Check the hostname, port and prefix.')
    if ':' in host:
        ipaddress.IPv6Address(host)
    elif not all(re.fullmatch(r'[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?',p)
                 for p in host.split('.')):
        raise ValueError('Invalid DNS name.')
    return raw.rstrip('/')+'/'


def module_url(base, code):
    if code and not SLUG.fullmatch(code):
        raise ValueError('Enter the module directory name only.')
    return endpoint(base)+(code+'/' if code else '')


def probe(url):
    """One TLS-verified GET. No credentials, redirects, cookies or body returned."""
    parsed = urlsplit(endpoint(url))
    conn = http.client.HTTPSConnection(parsed.hostname,parsed.port or 443,timeout=8,
                                       context=ssl.create_default_context())
    try:
        conn.request('GET', parsed.path, headers={'Connection':'close'})
        response = conn.getresponse()
        return response.status
    finally:
        conn.close()
