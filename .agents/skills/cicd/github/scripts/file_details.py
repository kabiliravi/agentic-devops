# SPDX-License-Identifier: GPL-3.0-only
"""Visible working-tree rows. Filesystem ownership and commit authorship are separate."""
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
import os
import subprocess

import git_ops as git


def owner(path):
    if os.name!='nt':
        return path.owner()
    import ctypes as c
    from ctypes import wintypes as w
    api = c.windll.advapi32
    sid,descriptor = c.c_void_p(),c.c_void_p()
    # SE_FILE_OBJECT, OWNER_SECURITY_INFORMATION. The descriptor owns the SID.
    if api.GetNamedSecurityInfoW(str(path),1,1,c.byref(sid),None,None,None,c.byref(descriptor)):
        return '-'
    try:
        name,domain = c.create_unicode_buffer(257),c.create_unicode_buffer(257)
        n,d,kind = w.DWORD(len(name)),w.DWORD(len(domain)),w.DWORD()
        if sid.value and api.LookupAccountSidW(None,sid,name,c.byref(n),domain,c.byref(d),c.byref(kind)):
            return name.value
        return '-'
    finally:
        c.windll.kernel32.LocalFree(descriptor)


def safe(value):
    return ''.join(c if c.isprintable() else '?' for c in value)


def local_info(path):
    try:
        info = path.lstat()
        stamp = datetime.fromtimestamp(info.st_mtime).strftime('%Y-%m-%d %H:%M:%S')
    except (OSError,OverflowError,ValueError):
        return '-','-'
    try:
        account = '-' if path.is_symlink() else safe(owner(path))
    except (KeyError,OSError,ValueError,NotImplementedError):
        account = '-'
    return stamp,account


def last_author(root,head,name):
    try:
        result = git.call(['git','--literal-pathspecs','log','-1','--format=%an',head,'--',name],root)
        if not result.returncode:
            return safe(result.stdout.strip()) or '-'
    except (OSError,subprocess.SubprocessError):
        pass
    return '-'


class Details:
    def __init__(self,root):
        self.root = root
        self.head = None
        self.authors = {}

    def refresh(self):
        result = git.call(['git','rev-parse','--verify','HEAD'],self.root)
        head = result.stdout.strip() if not result.returncode else ''
        if head!=self.head:
            self.authors.clear()
            self.head = head

    def rows(self,paths):
        missing = [n for n in paths if n not in self.authors]
        if missing and self.head:
            with ThreadPoolExecutor(max_workers=4) as pool:
                values = pool.map(lambda n:last_author(self.root,self.head,n),missing)
                self.authors.update(zip(missing,values))
        return {n:(*local_info(self.root/n),self.authors.get(n,'-')) for n in paths}


def row(width,label,stamp,account,author):
    if width<64:
        return label[:width].ljust(width)
    author_width = min(28,max(10,width//6))
    owner_width = min(24,width//6) if width>=90 else 0
    tail = ' | '+stamp.ljust(19)+' | '+author[:author_width].ljust(author_width)
    if owner_width:
        tail += ' | '+account[:owner_width].ljust(owner_width)
    space = width-len(tail)
    if len(label)>space:
        label = label[:space-3]+'...'
    return label.ljust(space)+tail
