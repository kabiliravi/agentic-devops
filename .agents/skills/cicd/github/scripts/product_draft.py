"""Build a reviewable product repository without publishing private planning inputs."""
import json
import hashlib
from pathlib import Path
from product_checkout import check, git
from runtime import ui as console


RUNNER = '''"""Local product readiness checks. No network or credentials required."""
import json
from pathlib import Path
import sys

SKILL = Path(__file__).resolve().parents[1]
ROOT = SKILL.parents[2]


def verify():
    plan = json.loads((ROOT/'docs/mvp.json').read_text('utf8'))
    if plan['product'] != SKILL.name:
        raise ValueError('Product and skill names differ.')
    for name in ('SKILL.md','README.md','references/plan.md','scripts/cli.py'):
        if not (SKILL/name).is_file():
            raise ValueError('Missing '+name)
    print('Verified product structure for',plan['product'])
    print('Next: review docs/MVP.md and add acceptance tests before release.')


if __name__ == '__main__':
    if '--check' in sys.argv:
        verify()
    else:
        while True:
            choice = input('[M] Read MVP  [C] Check structure  [P] Release plan  [X] Exit > ').upper()
            if choice=='X':
                break
            if choice=='C':
                verify()
            elif choice in ('M','P'):
                file = ROOT/'docs/MVP.md' if choice=='M' else SKILL/'references/plan.md'
                print(file.read_text('utf8'))
'''


def scaffold(plan, items, templates):
    slug = plan['product']
    base = '.agents/skills/'+slug
    counts = {kind:sum(item['kind']==kind for item in items) for kind in ('feature','issue')}
    summary = {'product':slug,'project':plan['project'],'stack':plan['stack'],'planned':counts}
    paths = {
        'docs/mvp.json':json.dumps(summary,indent=2,ensure_ascii=False)+'\n',
        'docs/MVP.md':f"""# {plan['project']}

Initial draft for {slug}. Review the project board and define acceptance criteria before implementation.

## Planned scope

- Features: {counts['feature']}
- Issues: {counts['issue']}

Review [technology decisions](mvp.json) and [product skill](../{base}/README.md).
Run `bash .agents/skills/start.sh` or use the Windows launcher. This is a project skeleton.
""",
        base+'/SKILL.md':f"""---
name: {slug}
description: Review the product MVP, validate repository structure and prepare the next delivery step.
---

# {slug}

Read docs/MVP.md and docs/mvp.json from the project root. Confirm the selected issue,
scope and acceptance criteria before proposing code. Use scripts/cli.py --check.
Review changes and tests before publishing. Never commit credentials or private drafts.
Revert a reviewed commit to roll back. Deployment requires separate authorization.
""",
        base+'/scripts/cli.py':RUNNER,
        base+'/README.md':f'# {slug}\n\nOpen the launcher here or run python scripts/cli.py --check.\n\n## Walk through the task\n\n1. Read the MVP.\n2. Check the project layout.\n3. Review the release plan.\n',
        base+'/references/plan.md':'# Release review\n\n- [ ] Link an issue and acceptance tests.\n- [ ] Review CI results and license.\n- [ ] Confirm deployment, monitoring and rollback.\n',
        **templates
    }
    for folder,prefix in [('.agents/skills',slug+'/'),(base,'')]:
        entry = prefix+'scripts/cli.py'
        paths[folder+'/start.sh'] = '#!/bin/sh\nset -eu\ncd "$(dirname "$0")"\nif command -v python3 >/dev/null; then exec python3 -B '+entry+' "$@"; fi\nexec python -B '+entry+' "$@"\n'
        paths[folder+'/start.bat'] = '@echo off\npython -B "%~dp0'+entry.replace('/','\\')+'" %*\n'
        paths[folder+'/start.ps1'] = "python -B (Join-Path $PSScriptRoot '"+entry+"') @args\nexit $LASTEXITCODE\n"
    return paths


def write_new(root, paths):
    missing = []
    for name,text in paths.items():
        path = root/name
        check(path.resolve()==path and path.is_relative_to(root) and not path.is_symlink(),'Unsafe path: '+name)
        if path.exists():
            check(path.is_file() and path.read_text('utf8')==text,'Existing file differs: '+name+'. No overwrite.')
        else:
            missing.append(name)
    for name in missing:
        path = root/name
        path.parent.mkdir(parents=True,exist_ok=True)
        with path.open('x',encoding='utf8',newline='\n') as stream:
            stream.write(paths[name])


def verify_blobs(root,paths,revision=None):
    listing = (git(root,'ls-tree','-r','-z',revision,'--',*paths) if revision
               else git(root,'ls-files','--stage','-z','--',*paths))
    found = {}
    for record in listing.split('\0'):
        if not record:
            continue
        meta,name = record.split('\t',1)
        mode,a,b = meta.split()
        check(mode in ('100644','100755'),'Expected a regular file: '+name)
        found[name] = b if revision else a
    for name,text in paths.items():
        data = text.encode('utf8')
        expected = hashlib.sha1(b'blob '+str(len(data)).encode()+b'\0'+data).hexdigest()
        check(found.get(name)==expected,'Git content differs from preview: '+name)


def publish(ui,root,plan,paths,url,branch):
    repo = plan['owner']+'/'+plan['product']
    def verify():
        for flag in ([],['--push']):
            check(git(root,'remote','get-url',*flag,'--all','origin')==url,'Unexpected origin. Review git remote -v.')
        check(git(root,'symbolic-ref','--short','HEAD')==branch,'Switch to the reviewed branch.')
        check(not git(root,'diff','--cached','--name-only'),'Review existing staged changes before publishing.')
    print('Checking local branch, staging area and upstream...')
    verify()
    git(root,'fetch','--no-tags','origin','refs/heads/'+branch+':refs/remotes/origin/'+branch)
    base = git(root,'rev-parse','refs/remotes/origin/'+branch)
    head = git(root,'rev-parse','HEAD')
    retry = head!=base
    if retry:
        check(git(root,'rev-list','--parents','-1','HEAD')==head+' '+base,'History differs. Review it manually.')
        changed = set(git(root,'diff','--name-only',base,head).splitlines())
        check(changed and changed<=set(paths),'Unrelated commits found. No push.')
        verify_blobs(root,paths,head)
    elif all((root/n).is_file() and (root/n).resolve()==root/n and (root/n).read_text('utf8')==v for n,v in paths.items()):
        tracked = set(git(root,'ls-files','--',*paths).splitlines())
        if tracked==set(paths) and not git(root,'diff','--name-only','HEAD','--',*paths):
            print('Draft already published and verified:',head[:12])
            return True
    title = 'feat: bootstrap '+plan['product']+' MVP and product skill'
    body = ('Document the selected stack and planned feature and issue counts. Add a runnable product skill, '
            'release checklist and GitHub delivery templates. Keep private planning exports outside version control.')
    if retry:
        title = git(root,'log','-1','--format=%s')
        body = git(root,'log','-1','--format=%b')
    else:
        title = ui.ask('Commit title',default=title)
        body = ui.edit('Commit details | Ctrl+O accepts',body,2000)
    check(bool(title.strip()) and title.isprintable(),'Provide a single-line commit title.')
    console.show_help('Review initial Git draft',f'{repo} | {branch} | {plan["visibility"]}\n{title}\n\n{body}\n'+
                      ''.join('\n--- '+name+'\n'+text for name,text in paths.items()))
    print('Push to',url,branch,'| Actions may run. Excludes raw planning files, work item titles and budgets.')
    if ui.ask('Type PUSH '+repo+' to publish this draft')!='PUSH '+repo:
        return False
    verify()
    check(git(root,'rev-parse','HEAD')==head,'HEAD changed. Review again.')
    if not retry:
        git(root,'var','GIT_AUTHOR_IDENT')
        git(root,'var','GIT_COMMITTER_IDENT')
        write_new(root,paths)
        git(root,'-c','core.autocrlf=input','add','--',*paths)
        changed = set(git(root,'diff','--cached','--name-only').splitlines())
        check(changed and changed<=set(paths),'Inspect staged changes before retrying.')
        verify_blobs(root,paths)
        git(root,'commit','-m',title,'-m',body)
        head = git(root,'rev-parse','HEAD')
    verify()
    check(git(root,'rev-list','--parents','-1',head)==head+' '+base,'Unexpected commit history.')
    check(set(git(root,'diff','--name-only',base,head).splitlines())<=set(paths),'Unexpected commit files.')
    verify_blobs(root,paths,head)
    print('Publishing',head[:12],'to',repo,branch)
    git(root,'push','origin',head+':refs/heads/'+branch)
    remote = git(root,'ls-remote','--heads','origin','refs/heads/'+branch)
    check(remote.split('\t')[0]==head,'Push result uncertain. Check GitHub before retrying.')
    print('Verified remote commit',head)
    return True
