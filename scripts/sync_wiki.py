# SPDX-License-Identifier: GPL-3.0-only
"""Reconcile the sibling wiki with GitHub without force pushing."""
import argparse
import subprocess
import sys

import wiki_links as guides


def git(folder, *args):
    return subprocess.check_output(['git', *args], cwd=folder).decode('utf-8-sig')


def resolve(wiki, source, repo, remote, names):
    """Only auto-resolve pages reproduced exactly from both source revisions."""
    pages = guides.guides()
    by_file = {title+'.md': path for path,title in pages.items()}
    replacements = {}
    for name in names:
        if not (wiki/name).is_file() or (wiki/name).is_symlink():
            return False
        if name == 'Home.md':
            local = git(wiki,'show','HEAD:Home.md')
            upstream = git(wiki,'show',remote+':Home.md')
            baseline = git(wiki,'merge-base','HEAD',remote).strip()
            old = git(wiki,'show',baseline+':Home.md')
            if any(x.count(guides.START)!=1 or x.count(guides.END)!=1 for x in (old,local,upstream)):
                return False
            if guides.merge(local,'') != guides.merge(old,''):
                return False
            replacements[name] = guides.merge(upstream,guides.links(repo,pages))
        elif name in by_file:
            path = by_file[name]
            original = git(source,'show','origin/main:'+path)
            current = guides.render(repo,path,pages)
            if (git(wiki,'show','HEAD:'+name)!=current or
                    git(wiki,'show',remote+':'+name)!=guides.render(repo,path,pages,original)):
                return False
            replacements[name] = current
        else:
            return False
    for name,content in replacements.items():
        (wiki/name).write_bytes(content.encode())
        git(wiki,'add','--',name)
    return True


def reconcile(wiki,source,repo):
    if git(wiki,'branch','--show-current').strip()!='master' or git(wiki,'status','--porcelain'):
        raise ValueError('Use a clean wiki master checkout.')
    if not (wiki/'.git').is_dir() or (wiki/'.git/MERGE_HEAD').exists():
        raise ValueError('Use the original wiki checkout with no merge in progress.')
    git(wiki,'fetch','origin','master')
    remote = git(wiki,'rev-parse','FETCH_HEAD').strip()
    head = git(wiki,'rev-parse','HEAD').strip()
    base = git(wiki,'merge-base',head,remote).strip()
    if base == remote:
        return
    if base == head:
        git(wiki,'merge','--ff-only',remote)
        return
    try:
        result = subprocess.run(['git','merge','--no-ff','--no-commit',remote],cwd=wiki)
        if result.returncode:
            names = git(wiki,'diff','--name-only','--diff-filter=U','-z').rstrip('\0').split('\0')
            print('Conflicting pages:',ascii(names))
            if result.returncode!=1 or not names[0]:
                raise ValueError('Merge failed. Inspect Git status.')
            git(source,'fetch','origin','main')
            if not resolve(wiki,source,repo,remote,names):
                raise ValueError('Manual review required. Merge origin/master in the wiki and inspect conflicting pages.')
        git(wiki,'diff','--cached','--check')
        git(wiki,'commit','-m','Merge upstream wiki updates with local skill guides')
    except BaseException:
        if (wiki/'.git/MERGE_HEAD').exists():
            git(wiki,'merge','--abort')
        raise


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--push',action='store_true')
    args = parser.parse_args()
    source = guides.ROOT
    wiki = source.with_name(source.name+'.wiki')
    repo = 'kabiliravi/agentic-devops'
    for folder,suffix in ((source,''),(wiki,'.wiki')):
        url = git(folder,'remote','get-url','origin').strip().removesuffix('.git')
        if url not in ('https://github.com/'+repo+suffix,'git@github.com:'+repo+suffix):
            raise ValueError('Unexpected origin for '+str(folder))
        if git(folder,'remote','get-url','--push','origin')!=git(folder,'remote','get-url','origin'):
            raise ValueError('Separate push destination. Review remotes first.')
    reconcile(wiki,source,repo)
    print(git(wiki,'status','--short','--branch').strip())
    if args.push:
        git(wiki,'push','origin','HEAD:refs/heads/master')
        if git(wiki,'ls-remote','origin','refs/heads/master').split()[0]!=git(wiki,'rev-parse','HEAD').strip():
            raise ValueError('Remote master differs after push. Fetch and review again.')
        print('Verified wiki master.')


if __name__ == '__main__':
    try:
        main()
    except (ValueError,OSError,subprocess.CalledProcessError) as error:
        sys.exit(str(error))
