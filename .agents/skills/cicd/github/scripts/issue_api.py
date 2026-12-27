"""Public cloud issue APIs. No redirects or arbitrary destination URLs."""
import base64, html, json, os, re, subprocess
from urllib.parse import quote
from urllib.request import HTTPRedirectHandler, build_opener, Request
from urllib.error import HTTPError

TARGETS = {
 'G': ('GitHub','owner/repository'),
 'L': ('GitLab.com','numeric project ID'),
 'J': ('Jira Cloud','site-slug/project-key/issue-type-ID'),
 'D': ('Azure DevOps','organization/project/work-item-type'),
 'N': ('Linear','team UUID'),
 'A': ('Asana','project GID'),
 'C': ('ClickUp','list ID'),
 'T': ('Trello','list ID'),
 'O': ('Zoho Projects US','portal-ID/project-ID')}


def check(ok,message):
    if not ok:
        raise ValueError(message)


def validate(code,target):
    parts=target.split('/')
    check(len(parts)==TARGETS[code][1].count('/')+1 and all(
        re.fullmatch(r'[A-Za-z0-9_][A-Za-z0-9_. -]{0,127}',p) and p==p.strip()
        for p in parts),'Invalid destination. Use the displayed ID format.')
    if code=='J':
        check(re.fullmatch('[a-zA-Z0-9-]+',parts[0]) and parts[2].isdigit(),'Use site slug, project key and issue type ID.')
    if code=='G':
        check(' ' not in target,'Enter owner/repository.')
    return parts


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self,*args):
        return None


def call(url,auth,payload=None,mime='application/json'):
    req=Request(url,None if payload is None else json.dumps(payload).encode(),
        headers={**auth,'Content-Type':mime,'Accept':'application/json'})
    try:
        with build_opener(NoRedirect()).open(req,timeout=35) as response:
            return json.loads(response.read(4000000))
    except HTTPError as exc:
        raise ValueError(f'HTTP {exc.code}. Check target, permissions, required fields and rate limits.') from None


def gh(*args,payload=None):
    result=subprocess.run(['gh','api','--hostname','github.com',*args,*(['--input','-'] if payload else [])],
        input=json.dumps(payload) if payload else '',text=True,encoding='utf8',capture_output=True,
        timeout=80,env=dict(os.environ,GH_PROMPT_DISABLED='1'))
    check(result.returncode==0,'GitHub request failed. Check gh auth status, repository and Issues read/write access.')
    return json.loads(result.stdout)


def github_review(repo,title):
    validate('G',repo)
    account=gh('user')['login']
    meta=gh('repos/'+repo)
    check(meta['full_name'].lower()==repo.lower() and meta['has_issues'] and not meta['archived'],
          'Check repository identity, archive status and issue settings.')
    print('GitHub account',account,'|',repo,'|',meta['visibility'])
    pages=gh('repos/'+repo+'/issues?state=all&per_page=100','--paginate','--slurp')
    for page in pages:
        for row in page:
            if 'pull_request' not in row and row['title'].strip().casefold()==title.strip().casefold():
                print('Matching issue already exists',row['html_url'])
                return None
    return account


def create(code,target,title,body,token='',user=''):
    parts=validate(code,target)
    auth={'Authorization':'Bearer '+token}
    mime='application/json'
    key='name'
    if code=='G':
        check(gh('user')['login']==user,'GitHub account changed.')
        url='repos/'+target+'/issues'
        number=int(gh(url,payload={'title':title,'body':body})['number'])
        row=gh(url+'/'+str(number))
        check(row['number']==number and row['title']==title and row['body'].replace('\r\n','\n').strip()==body.strip(),
              'Check the posted GitHub issue before retrying.')
        return f'https://github.com/{target}/issues/{number}'
    if code=='N':
        url='https://api.linear.app/graphql'
        auth={'Authorization':token}
        data=call(url,auth,{'query':'mutation($input:IssueCreateInput!){issueCreate(input:$input){success issue{id}}}',
            'variables':{'input':dict(teamId=target,title=title,description=body)}})['data']['issueCreate']
        check(data['success'],'Check Linear team access.')
        row=call(url,auth,{'query':'query($id:String!){issue(id:$id){id title url}}',
            'variables':{'id':data['issue']['id']}})['data']['issue']
        check(row['title']==title and row['id']==data['issue']['id'],'Check Linear issue.')
        return row['url']
    if code=='L':
        url=f'https://gitlab.com/api/v4/projects/{target}/issues'
        auth={'PRIVATE-TOKEN':token}
        payload=dict(title=title,description=body)
        key='title'
    elif code in ('J','D'):
        auth={'Authorization':'Basic '+base64.b64encode((user+':'+token).encode()).decode()}
        if code=='J':
            site,project,kind=parts
            url=f'https://{site}.atlassian.net/rest/api/3/issue'
            paragraphs=[dict(type='paragraph',content=[dict(type='text',text=line)] if line else []) for line in body.splitlines()]
            payload={'fields':dict(project=dict(key=project),issuetype=dict(id=kind),summary=title,
                                   description=dict(type='doc',version=1,content=paragraphs))}
        else:
            org,project,kind=map(quote,parts)
            url=f'https://dev.azure.com/{org}/{project}/_apis/wit/workitems'
            mime='application/json-patch+json'
            payload=[dict(op='add',path='/fields/System.'+k,value=v) for k,v in
                     [('Title',title),('Description','<pre>'+html.escape(body)+'</pre>')]]
    elif code=='A':
        url='https://app.asana.com/api/1.0/tasks'
        payload={'data':dict(name=title,notes=body,projects=[target])}
    elif code=='C':
        url=f'https://api.clickup.com/api/v2/list/{target}/task'
        auth={'Authorization':token}
        payload=dict(name=title,markdown_description=body)
    elif code=='T':
        check(user.isalnum() and token.isalnum(),'Invalid Trello key or token.')
        auth={'Authorization':f'OAuth oauth_consumer_key="{user}", oauth_token="{token}"'}
        url='https://api.trello.com/1/cards'
        payload=dict(idList=target,name=title,desc=body)
    elif code=='O':
        url=f'https://projects.zoho.com/api/v3/portal/{parts[0]}/projects/{parts[1]}/issues'
        auth={'Authorization':'Zoho-oauthtoken '+token}
        payload=dict(name=title,description=html.escape(body).replace('\n','<br>'))
    created=call(url+('/$'+kind+'?api-version=7.1' if code=='D' else ''),auth,payload,mime)
    if code=='A':
        created=created['data']
    if code=='O':
        created=created.get('issues',[created])[0]
    field={'L':'iid','A':'gid','J':'key'}.get(code,'id')
    ident=quote(str(created[field]),safe='')
    if code=='C':
        url='https://api.clickup.com/api/v2/task'
    row=call(url+'/'+ident+{'D':'?api-version=7.1','A':'?opt_fields=name,permalink_url'}.get(code,''),auth)
    if code=='A':
        row=row['data']
    if code=='O':
        row=row.get('issues',[row])[0]
    actual=row['fields']['summary'] if code=='J' else row['fields']['System.Title'] if code=='D' else row[key]
    check(actual==title,'Unexpected title. Check the tracker before retrying.')
    return row.get('web_url') or row.get('permalink_url') or row.get('url') or ident
