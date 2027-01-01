# SPDX-License-Identifier: GPL-3.0-only
"""Provider sign-in, safe connection checks and explicit origin repair."""
import os
from pathlib import Path
import re
import shutil
import subprocess
import webbrowser

import git_credentials as credentials
from forge_providers import PROVIDERS

GUIDES = {
    'github.com': (
        'https://github.com/settings/personal-access-tokens/new',
        'Select the resource owner, expiry and only the repositories needed. '
        'Grant Contents read for clone/pull or read and write for push. '
        'For private organizations check approval and SSO. Workflow files may require Workflows write.',
        'https://github.com/settings/ssh/new',
        'https://docs.github.com/en/authentication/keeping-your-account-and-data-secure/githubs-ssh-key-fingerprints'),
    'gitlab.com': (
        'https://gitlab.com/-/user_settings/personal_access_tokens',
        'Create a personal access token with expiry. Include read_user for verification, '
        'read_repository for clone/pull or write_repository for push. Add read_api for private groups.',
        'https://gitlab.com/-/user_settings/ssh_keys',
        'https://docs.gitlab.com/user/gitlab_com/#ssh-host-keys-fingerprints'),
    'bitbucket.org': (
        'https://id.atlassian.com/manage-profile/security/api-tokens',
        'Choose Create API token with scopes, select Bitbucket and set an expiry. '
        'Include User read for verification, Repositories read for clone/pull and write for push. '
        'Add Workspace read for listing memberships. Use your Atlassian email for API access.',
        'https://bitbucket.org/account/settings/ssh-keys/',
        'https://support.atlassian.com/bitbucket-cloud/docs/configure-ssh-and-two-step-verification/')
}


def page(ui, link):
    print(link)
    if not os.getenv('SKILL_REMOTE_STAGE') and not os.getenv('SSH_CONNECTION'):
        if ui.ask('Type OPEN to launch the official site, Enter to continue') == 'OPEN':
            if not webbrowser.open(link):
                print('Open the link manually in your trusted browser.')


def token_setup(ui, provider):
    host = provider.site
    link, scopes, _, _ = GUIDES[host]
    print(scopes)
    if not credentials.available(host):
        print('Local encryption unavailable. Check your OS profile before creating a token.')
        print('You can still verify identity, but saving requires a working encryption backend.')
    print('Copy the token when generated. Do not put it in chat, Git URLs or shell commands.')
    page(ui,link)
    account = ui.ask('Atlassian email') if host=='bitbucket.org' else ''
    secret = ui.ask('Paste token here only (hidden, blank cancels)',secret=True)
    if not secret:
        return
    identity = provider.authenticate(account,secret)
    path = credentials.vault(host).path
    print('Verified identity:',ascii(identity))
    print('Save for HTTPS Git and API access to',host,'under this OS account:',path)
    print('Saving replaces this provider login. Other programs running as you can use it.')
    if ui.ask('Type SAVE to encrypt locally, Enter to discard')=='SAVE':
        try:
            until = credentials.expiration(ui.ask)
            if not until:
                return
            credentials.save(host,account or identity,secret,until)
        except (OSError, subprocess.SubprocessError):
            raise ValueError('Token not saved. Check user profile, directory permissions and DPAPI or systemd-creds --user. No plaintext fallback.') from None
        print('Saved. Retry the reviewed command. Token expiry and revocation still apply.')


def ssh_url(url):
    import git_ops as git
    remote = git.endpoint(url)
    if remote.hostname not in GUIDES or remote.port:
        raise ValueError('Confirm the SSH clone URL and port with the Git host administrator.')
    return 'git@'+remote.hostname+':'+remote.path.strip('/')


def explain(stderr, url):
    message = stderr.lower()
    if 'host key verification' in message or 'identification has changed' in message:
        print('Host key not trusted or changed. Verify the fingerprint with the provider before proceeding.')
    elif 'publickey' in message:
        print('SSH key rejected. Check the agent, account, registered key and SSO authorization.')
    elif 'non-fast-forward' in message or 'fetch first' in message:
        print('Branch diverged. Review incoming commits before pulling. Changing credentials cannot resolve this.')
    elif 'protected branch' in message or 'gh006' in message or 'pre-receive hook' in message:
        print('Check branch rules. Push a permitted feature branch and open a review.')
    elif 'could not resolve' in message:
        print('DNS failure. Check the hostname, network and configured proxy.')
    elif 'certificate' in message or 'ssl' in message:
        print('TLS verification failed. Check clock and trusted CA settings. Keep verification enabled.')
    elif '403' in message or 'permission' in message or 'denied' in message:
        print('Access denied. Check membership, token permissions, organization approval, SSO and branch rules.')
    elif 'repository not found' in message or '404' in message:
        print('Check the remote path, account and access to the private repository.')
    elif 'failed to connect' in message or 'timed out' in message:
        print('Connection failed before authentication. Check network, proxy and outbound port access.')
    else:
        print('Check the remote address, token expiry, repository permissions and network.')
    if url.startswith('https://'):
        try:
            alternative = ssh_url(url)
        except ValueError:
            print('Ask the server administrator for its SSH clone URL.')
        else:
            print('If HTTPS remains unavailable, use K for SSH setup and test:',alternative)


def key_setup(ui, host):
    path = Path.home()/'.ssh'/('id_ed25519_'+host.split('.')[0])
    print('Dedicated key:',path)
    if not path.exists() and not path.with_suffix('.pub').exists():
        print('Use a passphrase at the OpenSSH prompt. Your private key stays on this machine.')
        if ui.ask('Type GENERATE to create this Ed25519 key, Enter to skip')=='GENERATE':
            path.parent.mkdir(mode=0o700,exist_ok=True)
            if path.is_symlink() or path.with_suffix('.pub').is_symlink():
                raise ValueError('Choose a trusted key location.')
            if subprocess.run(['ssh-keygen','-t','ed25519','-a','64','-f',str(path),'-C',host]).returncode:
                raise ValueError('Key generation stopped.')
    public = path.with_suffix('.pub')
    if public.is_file() and not public.is_symlink() and public.stat().st_size < 4096:
        fields = public.read_text().split()
        if len(fields)>=2 and fields[0]=='ssh-ed25519' and re.fullmatch(r'[A-Za-z0-9+/]+=*', fields[1]):
            print('Public key to register:',*fields[:2])
    print('Register the .pub file only. Never paste a private key.')
    page(ui, GUIDES[host][2])
    print('Use A to load your key in the current SSH agent. Suggested file:',path)


def ssh_test(ui,host):
    print('Compare the server fingerprint before accepting a new host:',GUIDES[host][3])
    print('Stop on mismatch. OpenSSH may write a verified first connection to known_hosts.')
    if ui.ask('Type TEST to connect with OpenSSH')!='TEST':
        return
    result = subprocess.run(['ssh','-T','-o','ConnectTimeout=10','-o','ForwardAgent=no',
        '-o','StrictHostKeyChecking=ask','-o','PasswordAuthentication=no',
        '-o','KbdInteractiveAuthentication=no','git@'+host])
    print('SSH exit', result.returncode, '| GitHub can return 1 after successful identification.')
    print('Check the account in the greeting. Use a repository read test to verify actual access.')


def probe(url):
    import git_ops as git
    args = [*git.GIT,'ls-remote','--',url,'HEAD']
    result = git.call(credentials.git_command(args,url),timeout=35)
    if result.returncode:
        explain(result.stderr,url)
        return False
    print('Repository read succeeded:',url,'| Push permissions and branch policies still apply.')
    return True


def switch(ui,url,folder):
    import git_ops as git
    if ui.data.get('pending'):
        raise ValueError('Use Q to reconcile the pending change before changing origin.')
    path = git.destination(folder)
    if not url.startswith('https://') or git.origin(path)!=url or git.origin(path,True)!=url:
        raise ValueError('Expected matching HTTPS fetch and push URLs. Check E for remotes.')
    if git.call(['git','config','--get-all','remote.origin.pushurl'],path).returncode != 1:
        raise ValueError('Explicit push URL found or unknown. Review separately before switching.')
    target = ssh_url(url)
    if not probe(target):
        return
    print('Checkout:',path,'| Previous HTTPS origin:',url)
    git.show('Rollback command for this checkout',['git','remote','set-url','origin',url])
    git.execute(ui,'remote','Switch origin to the verified SSH address',
                ['git','remote','set-url','origin',target],path,url,True)
    if git.origin(path)!=target or git.origin(path,True)!=target:
        raise ValueError('Unexpected URL rewrite. Inspect remote configuration before use.')
    ui.remember('repos',[x for x in ui.data['repos'] if x!=[url,folder]])
    git.remember(ui,target,folder)
    print('Verified SSH fetch and push addresses. No push was performed.')
    return target


def menu(ui, name, url='', folder=''):
    import git_ops as git
    provider = next(p for p in PROVIDERS if p.name==name)
    host = provider.site
    item = credentials.vault(host)
    while True:
        rows = [('N','+','Create or replace a provider token'),('D','?','Check tools and saved token'),
                ('G','+','Generate and register an SSH key'),('A','+','Load an existing key into ssh-agent'),
                ('T','>','Test SSH identity and verify host fingerprint'),
                ('F','-','Forget the encrypted provider token')]
        if url:
            rows += [('R','?','Test current remote read access'),('S','?','Test SSH repository access')]
            if folder and url.startswith('https://'):
                rows.append(('M','>','Switch origin to SSH after a successful read test'))
        try:
            key = ui.menu(name+' / Sign-in and troubleshooting',rows+[('B','<','Back')])
            if key=='B':
                return
            if key=='N':
                token_setup(ui,provider())
            elif key=='D':
                for tool in ('git','ssh','ssh-add','ssh-keygen'):
                    print(tool,shutil.which(tool) or 'missing')
                if shutil.which('ssh-add'):
                    status = subprocess.run(['ssh-add','-l'],capture_output=True,timeout=10)
                    print({0:'SSH agent has identities.',1:'SSH agent has no identities.'}.get(
                        status.returncode,'Agent unavailable. Windows: Get-Service ssh-agent. Linux: check SSH_AUTH_SOCK.'))
                print('Local encryption:', 'verified' if credentials.available(host) else
                      'unavailable. Check Windows DPAPI or Linux systemd-creds --user.')
                print('Provider token location:',item.path)
                saved = credentials.stored(host)
                if saved:
                    print('Verified provider identity:',ascii(provider().authenticate(*saved)))
                else:
                    print('No saved provider token. N opens creation instructions.')
            elif key=='G':
                key_setup(ui,host)
            elif key=='A':
                git.login(ui,'git@'+host+':account/repository.git')
            elif key=='T':
                ssh_test(ui,host)
            elif key=='R':
                probe(url)
            elif key=='S':
                probe(ssh_url(url))
            elif key=='M':
                changed = switch(ui,url,folder)
                if changed:
                    return changed
            elif key=='F':
                item.check()
                if item.path.is_file() and ui.ask('Type FORGET to remove this local token')=='FORGET':
                    item.path.unlink()
                    print('Local token removed. Revoke it at the provider to invalidate it.')
        except (ValueError,OSError,subprocess.SubprocessError) as exc:
            print(str(exc) if isinstance(exc,ValueError) else 'Check network, OS credential protection and OpenSSH tools.')
