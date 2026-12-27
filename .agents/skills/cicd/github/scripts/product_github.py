"""Reviewed GitHub.com provisioning. Only use the signed-in GitHub CLI account."""
import base64
import time
import json
import os
from pathlib import Path
import re
import subprocess
import sys
from urllib.parse import quote

from product_checkout import setup, destination
from product_draft import scaffold, publish, write_new
from runtime import UI, Jump, ui as console

WORKFLOW = """name: MVP checks
on:
  pull_request:
  push:
  workflow_dispatch:
permissions:
  contents: read
jobs:
  review:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@11bd71901bbe5b1630ceea73d27597364c9af683
        with:
          persist-credentials: false
      - name: Validate project and issue templates
        run: |
          test -s README.md
          python -c "from pathlib import Path; assert all(p.read_text().startswith('---') for p in Path('.github/ISSUE_TEMPLATE').glob('*.md'))"
      - name: Run available Python tests
        run: |
          if [ -d tests ]; then python -m unittest discover -s tests; else echo "::warning::Add application tests before release"; fi
"""
LICENSES = {'MIT','Apache-2.0','GPL-3.0','LGPL-3.0','MPL-2.0','BSD-3-Clause','AGPL-3.0'}
PATH = '.github/workflows/mvp.yml'


def require(condition, message):
    if not condition:
        raise ValueError(message)


def gh(*args, payload=None, raw=False, missing=False):
    env = dict(os.environ, GH_HOST='github.com', GH_PROMPT_DISABLED='1', GH_NO_UPDATE_NOTIFIER='1')
    env.pop('GH_REPO',None)
    result = subprocess.run(['gh',*args,*(['--input','-'] if payload is not None else [])],
                            input=json.dumps(payload) if payload is not None else '',
                            text=True,encoding='utf8',capture_output=True,env=env,timeout=75)
    if result.returncode:
        if missing and 'HTTP 404' in result.stderr:
            return None
        raise ValueError('GitHub CLI failed. Check gh auth status, owner, project scope, SSO, workflow permission and network. Inspect remote state before retrying.')
    return result.stdout.strip() if raw else json.loads(result.stdout)


def load(path, ui=None):
    path = Path(path).expanduser()
    require(path.is_file() and not path.is_symlink() and path.stat().st_size<200000,'Select a trusted product.json export.')
    bundle = json.loads(path.read_text('utf8'))
    p, items = bundle['plan'], bundle['items']
    require(isinstance(p,dict) and isinstance(p.get('stack'),dict),'Invalid snapshot.')
    require(bundle['schema']==1 and p['mode']=='GitHub only','Export a GitHub only plan first.')
    if p['owner']=='' and ui:
        p['owner'] = ui.ask('GitHub account or organization for this session')
    require(re.fullmatch('[a-zA-Z0-9][a-zA-Z0-9-]{0,38}',p['owner']) and
            re.fullmatch('[a-z0-9]+(?:-[a-z0-9]+)*',p['product']) and len(p['product'])<=70,
            'Set a valid GitHub owner and product slug in the wizard.')
    require(p['stack'].get('Planning')=='GitHub Projects' and p['stack'].get('CI/CD')=='GitHub Actions'
            and p['stack'].get('Source control') in ('GitHub Free','GitHub Team'),
            'Review GitHub planning, source control and CI choices.')
    require(p['visibility'] in ('private','public') and p['license'] in LICENSES | {'Undecided','Custom','Proprietary EULA'},
            'Review visibility and licensing.')
    require(p['visibility']=='private' or p['license'] in LICENSES,'Public publication requires a reviewed open-source selection.')
    require(p['project'].isprintable() and 1<=len(p['project'])<=90 and p['project']==p['project'].strip(),'Invalid project title.')
    require(isinstance(items,list) and len(items)<=50,'Review backlog size.')
    for item in items:
        require(item['kind'] in ('feature','issue') and item['tracker']=='GitHub Issues' and
                item['title'].isprintable() and 1<=len(item['title'])<=150,'Invalid GitHub work item.')
    for kind in ('feature','issue'):
        require(p['stack'][kind.title()+' tracking'] in ('None','GitHub Issues'),'Check issue or feature tracker.')
        if p['stack'][kind.title()+' tracking']=='None':
            require(not any(i['kind']==kind for i in items),'Remove disabled items first.')
    require(len({(i['kind'], i['title'].casefold()) for i in items})==len(items),'Remove duplicate work items.')
    return p,items


def files(p):
    result = {PATH:WORKFLOW, '.github/copilot-instructions.md':
              '# Product engineering\n\nUse GitHub Copilot for AI assistance. Reference the issue and acceptance criteria, include tests, and request review before release. Never commit credentials.\n'}
    if p['stack'].get('AI assistant')=='None':
        result.pop('.github/copilot-instructions.md')
    for kind in ('feature','issue'):
        if p['stack'][kind.title()+' tracking']=='GitHub Issues':
            result[f'.github/ISSUE_TEMPLATE/{kind}.md'] = (
                f"---\nname: {kind.title()}\nabout: Track a product {kind}\ntitle: '[{kind}] '\n---\n\n"
                "## Outcome\n\n## Acceptance checks\n\n## Evidence\n")
    return result


def project(owner,title):
    data = gh('project','list','--owner',owner,'--format','json','--limit','500','--closed')
    projects = data['projects']
    require(len(projects)<500 and len(projects)>=data.get('totalCount',0),'Project list truncated. Review in GitHub.')
    matches = [x for x in projects if x['title'].casefold()==title.casefold()]
    require(len(matches)<=1 and not any(x.get('closed') for x in matches),'Ambiguous or closed project. Choose another title.')
    return matches[0] if matches else None


def linked(repo,number):
    owner,name = repo.split('/')
    query = """query($owner:String!,$name:String!){repository(owner:$owner,name:$name){
      projectsV2(first:100){pageInfo{hasNextPage} nodes{number owner{... on User{login} ... on Organization{login}}}}
    }}"""
    result = gh('api','graphql',payload=dict(query=query,variables=dict(owner=owner,name=name)))
    projects = result['data']['repository']['projectsV2']
    require(not projects['pageInfo']['hasNextPage'],'Check repository projects manually. List truncated.')
    return any(x['number']==number and x['owner']['login'].lower()==owner.lower() for x in projects['nodes'])


def contents(repo, name):
    obj = gh('api',f'repos/{repo}/contents/{quote(name)}',missing=True)
    if obj is None:
        return None
    require(obj['type']=='file' and obj['encoding']=='base64','Unexpected file type.')
    return base64.b64decode(obj['content']).decode('utf8')


def inspect(p):
    repo = p['owner']+'/'+p['product']
    obj = gh('api','repos/'+repo,missing=True)
    if obj is not None:
        require(obj['full_name'].casefold()==repo.casefold() and obj['visibility']==p['visibility'] and
                not obj['archived'] and obj['has_issues'],'Repository identity, visibility, archive or issue settings differ.')
    return obj


def issue_map(repo):
    issues = gh('api','repos/'+repo+'/issues?state=all&per_page=100','--paginate','--slurp')
    result = {}
    for page in issues:
        for item in page:
            if 'pull_request' not in item:
                result.setdefault(item['title'].casefold(),[]).append(item)
    return result


def work(p,items,number,apply):
    owner = p['owner']
    repo = owner+'/'+p['product']
    existing = issue_map(repo)
    def board():
        data = gh('project','item-list',str(number),'--owner',owner,'--limit','1000','--format','json')
        require(len(data['items'])<1000 and len(data['items'])>=data.get('totalCount',0),'Project too large for automatic reconciliation.')
        urls = set()
        for row in data['items']:
            content = row.get('content') or {}
            url = content.get('url') or ''
            if not url and content.get('type')=='Issue' and content.get('repository')==repo:
                url = f"https://github.com/{repo}/issues/{content.get('number')}"
            urls.add(url.rstrip('/').lower())
        return urls
    present = board()
    pending = set()
    for i in items:
        title = '['+i['kind']+'] '+i['title']
        matches = existing.get(title.casefold(),[])
        require(len(matches)<=1,'Duplicate issue titles. Reconcile on GitHub first.')
        if not matches:
            if not apply:
                print('Missing',title)
                continue
            new = gh('api','repos/'+repo+'/issues','--method','POST',payload={'title':title,'body':'## Acceptance checks\n\n- [ ] Add test and review evidence.'})
            found = gh('api',f"repos/{repo}/issues/{int(new['number'])}")
            require(found['title']==title,'Issue verification failed.')
            matches = existing[title.casefold()] = [found]
        url = matches[0]['html_url']
        require(re.fullmatch('https://github.com/'+re.escape(repo)+r'/issues/\d+',url,re.I),'Unexpected issue URL.')
        if url.lower() not in present:
            if apply:
                gh('project','item-add',str(number),'--owner',owner,'--url',url,'--format','json')
                pending.add(url.lower())
                present.add(url.lower())
                print('Board link requested',url)
            else:
                print('Missing board link',url)
        else:
            print('Tracked',url)
    for delay in (0,1,2,4):
        if not pending:
            break
        if delay:
            print('Rechecking',len(pending),'project links in',delay,'seconds...')
            time.sleep(delay)
        pending -= board()
    if pending:
        raise ValueError('Board links still unverified. Use C to reconcile existing titles and links. Check project permissions and '+', '.join(sorted(pending)))



def execute(p, items, action, ui):
    owner,title = p['owner'],p['project']
    repo = owner+'/'+p['product']
    user = gh('api','user')['login']
    obj = inspect(p)
    if action=='A' and obj:
        print('Already exists:',repo,'|',obj['visibility'],'| signed in as',user)
        return obj
    if action=='A':
        print('GitHub did not return a visible repository. Check account and permissions before creating.')
    proj = project(owner,title) if action in ('B','C','S') else None
    print('Signed in as',user,'|',repo, p['visibility'], 'exists' if obj else 'not visible',
          '|',title, ('#'+str(proj['number'])) if proj else 'not checked or unavailable')
    if proj:
        print('Existing project',proj.get('url',''), '| Public:',proj.get('public','check on GitHub'))
        require(proj.get('public') is False or p['visibility']=='public','Verify project is private before linking private work.')
    if action=='S':
        if obj:
            for name,body in files(p).items():
                previous = contents(repo,name)
                print(name,'missing' if previous is None else 'matches' if previous==body else 'different')
            if proj:
                print('Project linked:',linked(repo,proj['number']))
                work(p,items,proj['number'],False)
            runs = gh('api',f'repos/{repo}/actions/runs?per_page=5')
            for run in runs['workflow_runs']:
                print('Run',run['id'],run['status'],run['conclusion'])
        return
    if action=='A':
        print('Create repository with README and optional GitHub license template:',p['license'])
        if p['license'] in LICENSES:
            template = gh('api','licenses/'+p['license'].lower())
            print(template['name'],template['html_url'],'| Review license terms and placeholders before distribution.')
    else:
        require(obj,'Verify the repository exists first. A hidden repository may also return 404.')
    if action=='B':
        print('Create or reuse this exact project and link to',repo)
    if action=='C':
        print('Existing issues with matching prefixed titles, including closed ones, will be linked.')
        require(proj and linked(repo,proj['number']),'Link the project first.')
        for item in items:
            print(item['kind'],item['title'])
        work(p,items,proj['number'],False)
    if action=='D':
        console.show_help('Review GitHub files', '\n'.join(name+'\n'+body for name,body in files(p).items()))
        print('Create missing files only. Actions can run immediately and consume minutes.')
        for name,body in files(p).items():
            before = contents(repo,name)
            require(before is None or before==body,'Existing file differs: '+name+'. Review it manually.')
            print(name, 'create' if before is None else 'already matches')
    phrase = action+' '+repo
    if ui.ask('Type '+phrase+' to approve this step only')!=phrase:
        return
    require(gh('api','user')['login']==user,'Account changed.')
    if obj:
        current = inspect(p)
        require(current and current['id']==obj['id'],'Target changed.')
    ui.event('product_pending')
    if action=='A':
        args = ['repo','create',repo,'--'+p['visibility'],'--add-readme']
        if p['license'] in LICENSES:
            args += ['--license',p['license'].lower()]
        gh(*args,raw=True)
        created = inspect(p)
        require(created and contents(repo,'README.md'),'Repository creation unverified.')
        if p['license'] in LICENSES:
            require(contents(repo,'LICENSE'),'Check selected license in GitHub.')
    elif action=='B':
        if not proj:
            proj = gh('project','create','--owner',owner,'--title',title,'--format','json')
        number = int(proj['number'])
        checked = project(owner,title)
        require(checked and checked['number']==number and (checked.get('public') is False or p['visibility']=='public'),'Verify project identity and access.')
        if not linked(repo,number):
            gh('project','link',str(number),'--owner',owner,'--repo',repo,raw=True)
        require(linked(repo,number),'Project link unverified.')
    elif action=='C':
        work(p,items,proj['number'],True)
    elif action=='D':
        for name,body in files(p).items():
            if contents(repo,name) is None:
                gh('api',f'repos/{repo}/contents/{name}','--method','PUT',payload={
                    'message':'chore: initialize '+name,'content':base64.b64encode(body.encode()).decode()})
            require(contents(repo,name)==body,'Verify remote file before retrying: '+name)
    ui.event('product_verified')
    if action=='A':
        print('Verified GitHub repository',repo)
        return created
    print('Verified step',action,'| use S to review the current state and Actions results.')
    return True


def guided(ui,path,p,items,retry=False):
    root = destination(path,p['product'])
    repo = p['owner']+'/'+p['product']
    print('1/5 | Checking GitHub API identity and repository',repo,flush=True)
    remote = inspect(p) if retry else execute(p,items,'A',ui)
    if not remote:
        print('No verified repository. W starts again, L initializes offline.')
        return
    if not retry:
        print('2/5 | Connect the local folder to the default branch',flush=True)
        if not setup(ui,path,p,remote):
            print('Local setup cancelled. W will reuse the GitHub repository.')
            return
    print('3/5 | Build a product skill, preview the commit and push',flush=True)
    paths = scaffold(p,items,files(p))
    if not publish(ui,root,p,paths,'https://github.com/'+repo+'.git',remote['default_branch']):
        print('Publication cancelled. T resumes from this checkout.')
        return
    print('4/5 | Create or link the MVP project',flush=True)
    if not execute(p,items,'B',ui):
        print('Project step cancelled. Resume with B, then C.')
        return
    if items:
        print('5/5 | Review GitHub issue titles and board membership',flush=True)
        if not execute(p,items,'C',ui):
            print('Issue sync cancelled. Resume with C.')
            return
    print('Setup complete. Use S to inspect Actions runs. Application implementation is still pending.')


def admin(ui,path=None,guided_start=False):
    import skill_ai
    original = skill_ai.PROVIDERS
    skill_ai.PROVIDERS = {'H':original['H']}
    try:
        path = path or ui.ask('Path to reviewed product.json')
        if not path:
            return
        path = Path(path).expanduser()
        if path.is_dir():
            path = path/'product.json'
        p,items = load(path,ui)
        preview = json.dumps({'plan':p,'items':items},indent=2,ensure_ascii=False)
        preview += ''.join('\n\n'+name+'\n'+body for name,body in files(p).items())
        if not guided_start:
            console.show_help('GitHub MVP | local snapshot and proposed files',preview)
        while True:
            try:
                if guided_start:
                    guided_start = False
                    guided(ui,path,p,items)
                    continue
                print('W: guided launch | T: resume draft | O: offline scaffold')
                print('H: gh auth login | L: local only | B/C: project scope | D: workflow permission')
                key = ui.menu(p['owner']+'/'+p['product']+' | '+p['project'],[
                    ('W','>','Guided GitHub launch from this export'),
                    ('H','>','Sign in to GitHub and configure HTTPS Git access'),
                    ('T','>','Resume draft commit or verify a failed push'),
                    ('O','>','Create product skill files locally only'),
                    ('S','>','Status / reconcile steps and latest Actions runs'),
                    ('A','>','Create or find GitHub repository and connect local folder'),('L','>','Initialize local Git only (offline)'),('B','>','Create or link GitHub Project'),
                    ('C','>','Sync feature and issue titles to project'),('D','>','Install Actions, templates and Copilot instructions'),
                    ('P','>','Preview exported decisions and generated files'),('0','<','Back')])
                if key=='0':
                    return
                if key in ('W','T'):
                    guided(ui,path,p,items,key=='T')
                elif key=='H':
                    print('Authorize gh for GitHub.com, Projects and workflows. This configures the Git credential helper for github.com.')
                    if ui.ask('Type LOGIN to continue')=='LOGIN':
                        subprocess.run(['gh','auth','login','--hostname','github.com','--web','--git-protocol','https','--scopes','project,workflow'],check=True)
                        subprocess.run(['gh','auth','setup-git','--hostname','github.com'],check=True)
                        print('Signed in as',gh('api','user')['login'],'| W resumes setup.')
                elif key=='O':
                    root = destination(path,p['product'])
                    paths = scaffold(p,items,files(p))
                    console.show_help('Local draft', ''.join(name+'\\n'+body+'\\n' for name,body in paths.items()))
                    if ui.ask('Type DRAFT to create the listed files locally')=='DRAFT':
                        write_new(root,paths)
                        print('Draft saved. W connects to GitHub. No push yet.')
                elif key=='L':
                    setup(ui,path,p)
                elif key=='P':
                    console.show_help('Plan',preview)
                else:
                    result = execute(p,items,key,ui)
                    if key=='A' and result:
                        setup(ui,path,p,result)
            except (OSError,subprocess.SubprocessError,ValueError,KeyError,TypeError) as exc:
                print(str(exc) if type(exc)==ValueError else 'Check gh, permissions and API response.')
                print('H signs in. W restarts setup. L initializes Git offline. T retries a draft push. S checks status.')
    finally:
        skill_ai.PROVIDERS = original


if __name__=='__main__':
    try:
        admin(UI('github-product'),sys.argv[1] if len(sys.argv)>1 else None, '--guided' in sys.argv[2:])
    except (Jump,KeyboardInterrupt,EOFError):
        pass
    except (OSError,ValueError,KeyError,TypeError,AttributeError):
        sys.exit('Cannot open the GitHub-only export. Check access, owner, visibility and license.')
