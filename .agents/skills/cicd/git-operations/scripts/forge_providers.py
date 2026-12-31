# SPDX-License-Identifier: GPL-3.0-only
"""Read-only SaaS adapters. Each login stays on its provider's HTTPS origin."""
import base64
import http.client
import json
import re
from urllib.parse import quote, urlencode, urlsplit

from skill_vault import Vault

LIMIT = 1024 * 1024


def esc(value):
    return quote(value, safe='')


class Cloud:
    def __init__(self):
        self.headers = {'User-Agent': 'git-operations', 'Accept': 'application/json'}

    def get(self, path, raw=False):
        conn = http.client.HTTPSConnection(self.host, timeout=25)
        try:
            headers = self.headers.copy()
            if raw:
                headers['Accept'] = '*/*' if self.name != 'GitHub' else 'application/vnd.github.raw+json'
            conn.request('GET', self.prefix + path, headers=headers)
            response = conn.getresponse()
            if response.status != 200:
                raise ValueError(f'{self.name} HTTP {response.status}. Check visibility, token scopes, ref and rate limits.')
            limit = LIMIT if raw else 8 * LIMIT
            body = response.read(limit + 1)
            if len(body) > limit:
                raise ValueError('File exceeds 1 MiB.' if raw else 'Listing too large. Use Git snapshot browsing.')
            if raw:
                return body
            return json.loads(body), response
        except (http.client.HTTPException, OSError, json.JSONDecodeError):
            raise ValueError('Cannot read provider response. Check network and API availability.') from None
        finally:
            conn.close()

    def login(self, ui):
        print('Read-only API access on', self.host)
        from git_credentials import stored
        shared = stored(self.site)
        if shared:
            print('Authenticated as', ascii(self.authenticate(*shared)))
            return
        vault = Vault(self.name + ' repository browser', 'https://' + self.host + self.prefix, ui.ask)
        saved = vault.choose()
        if saved:
            account, token = saved
        else:
            account = ui.ask('Atlassian email') if self.name == 'Bitbucket' else ''
            token = ui.ask('Read-only API token', secret=True)
        identity = self.authenticate(account,token)
        print('Authenticated as', ascii(identity))
        vault.verified(account or identity, token)

    def authenticate(self, account, token):
        if not token or not token.isascii() or not token.isprintable():
            raise ValueError('A valid read token is required.')
        if self.name == 'Bitbucket':
            if not account or ':' in account or not account.isprintable():
                raise ValueError('Enter the Atlassian account email.')
            value = base64.b64encode((account + ':' + token).encode()).decode()
            self.headers['Authorization'] = 'Basic ' + value
        elif self.name == 'GitLab':
            self.headers['PRIVATE-TOKEN'] = token
        else:
            self.headers['Authorization'] = 'Bearer ' + token
        profile, _ = self.get('/user')
        identity = profile.get('login') or profile.get('username') or profile.get('uuid')
        if not identity:
            raise ValueError('Cannot verify the selected account.')
        return identity

    def listing(self, path, page, params=None):
        size = 'pagelen' if self.name == 'Bitbucket' else 'per_page'
        result, headers = self.get(path + '?' + urlencode({size: 50, 'page': page, **(params or {})}))
        if self.name == 'Bitbucket':
            return result['values'], bool(result.get('next'))
        return result, bool(headers.getheader('X-Next-Page') or 'rel="next"' in (headers.getheader('Link') or ''))

    def url(self, repo):
        return 'https://' + self.site + '/' + repo + '.git'


class GitHub(Cloud):
    name, site, host, prefix = 'GitHub', 'github.com', 'api.github.com', ''

    def roots(self, page):
        rows, more = self.listing('/user/orgs', page)
        return [row['login'] for row in rows], more

    def repositories(self, root, page):
        path = '/users/' + esc(root) + '/repos' if root else '/user/repos'
        if root and 'Authorization' in self.headers:
            info, _ = self.get('/users/' + esc(root))
            if info['type'] == 'Organization':
                path = '/orgs/' + esc(root) + '/repos'
            elif info['login'].lower() == self.get('/user')[0]['login'].lower():
                path = '/user/repos'
                rows, more = self.listing(path, page, {'affiliation':'owner'})
                return [r['full_name'] for r in rows], more
        rows, more = self.listing(path, page)
        return [r['full_name'] for r in rows], more

    def tree(self, repo, ref, folder, page):
        base = '/repos/' + quote(repo) + '/git/trees/'
        data, _ = self.get(base + esc(folder or ref))
        if data.get('truncated'):
            raise ValueError('GitHub truncated this tree. Use Git snapshot browsing.')
        return [(x['path'], x['type']=='tree', x['sha']) for x in data['tree']
                if x['mode'] not in ('120000','160000')], False

    def blob(self, repo, ref, item):
        return self.get('/repos/' + quote(repo) + '/git/blobs/' + esc(item), True)


class GitLab(Cloud):
    name, site, host, prefix = 'GitLab', 'gitlab.com', 'gitlab.com', '/api/v4'

    def roots(self, page):
        rows, more = self.listing('/groups', page, {'min_access_level': 10})
        return [x['full_path'] for x in rows], more

    def repositories(self, root, page):
        if root.startswith('@'):
            path, params = '/users/'+esc(root[1:])+'/projects', {}
        elif root:
            path, params = '/groups/'+esc(root)+'/projects', {'include_subgroups':'true'}
        else:
            path, params = '/projects', {'membership':'true'}
        rows, more = self.listing(path, page, params)
        return [x['path_with_namespace'] for x in rows], more

    def tree(self, repo, ref, folder, page):
        params = {'path':folder}
        if ref != 'HEAD':
            params['ref'] = ref
        rows, more = self.listing('/projects/'+esc(repo)+'/repository/tree',page,params)
        return [(x['name'],x['type']=='tree',x['path'] if x['type']=='tree' else x['id'])
                for x in rows if x['mode'] not in ('120000','160000')], more

    def blob(self, repo, ref, item):
        return self.get('/projects/'+esc(repo)+'/repository/blobs/'+esc(item)+'/raw',True)


class Bitbucket(Cloud):
    name, site, host, prefix = 'Bitbucket', 'bitbucket.org', 'api.bitbucket.org', '/2.0'

    def roots(self, page):
        rows, more = self.listing('/user/workspaces', page)
        return [x.get('workspace',x)['slug'] for x in rows], more

    def repositories(self, root, page):
        rows, more = self.listing('/repositories/'+esc(root),page)
        return [x['full_name'] for x in rows], more

    def tree(self, repo, ref, folder, page):
        path = '/repositories/'+quote(repo)+'/src/'+esc(ref)+'/'+quote(folder)
        rows, more = self.listing(path.rstrip('/')+'/',page)
        return [(x['path'].split('/')[-1],x['type']=='commit_directory',x['path'])
                for x in rows if x['type'] in ('commit_directory','commit_file')], more

    def blob(self, repo, ref, item):
        return self.get('/repositories/'+quote(repo)+'/src/'+esc(ref)+'/'+quote(item),True)


PROVIDERS = (GitHub, GitLab, Bitbucket)


def workspace_name(provider, value):
    if '://' in value:
        parsed = urlsplit(value)
        if parsed.scheme != 'https' or parsed.netloc != provider.site or parsed.query or parsed.fragment:
            raise ValueError('Use a clean HTTPS workspace URL for the selected provider.')
        value = parsed.path.strip('/')
    if provider.name=='GitLab' and re.fullmatch(r'@[\w.-]+',value):
        return value
    if not re.fullmatch(r'[\w.-]+(?:/[\w.-]+)*', value) or any(
            part in ('.','..') for part in value.split('/')):
        raise ValueError('Enter a workspace or group path.')
    if '/' in value and provider.name != 'GitLab':
        raise ValueError('Enter only the owner or workspace slug.')
    return value
