# SPDX-License-Identifier: GPL-3.0-only
"""One sanitized result per Git action, including its checks and verification."""
from datetime import datetime, timezone
from contextlib import contextmanager
import subprocess
import re
import secrets

from runtime import ui

ACTIONS = [('G', '>', 'Guided check'), ('I', '#', 'Run history'), ('L', '?', 'Latest run log')]
RESULTS = {'found', 'missing', 'passed', 'failed', 'unknown', 'skipped'}


def run_folder(app):
    parent = ui.log_folder(app.slug)
    parent.mkdir(mode=0o700, exist_ok=True)
    if not ui.private(parent):
        raise OSError('Unsafe log directory')
    return parent / 'runs'


# Fixed operation labels only. Never persist Git output, URLs, paths or user input.
REASONS = {
    'invalid-path': 'The path must be inside the checkout. Press D then Enter to select a file.',
    'pathspec': 'Git could not match the path. Use D then Enter to choose a changed file.',
    'ignored': 'Git ignored the selected path. Review ignore rules before retrying.',
    'lock': 'Git reported an index lock problem. Check active processes and directory permissions. Do not remove a live lock.',
    'file-access': 'Git could not access a file or index. Check permissions and read-only attributes.',
    'identity': 'Git author or committer identity missing. Review user.name and user.email.',
    'disk': 'Insufficient storage or quota. Check available disk space.',
    'conflict': 'Unresolved merge conflicts. Inspect git status and resolve them first.',
    'host-key': 'SSH host verification failed. Verify the fingerprint with the provider.',
    'hook': 'A Git hook blocked this operation. Review the required checks.',
    'no-changes': 'No unstaged files. Review staged changes before committing.',
    'unchanged-index': 'Git add succeeded but did not change tracked index entries.',
    'pending': 'Not run. An earlier operation is pending. Use Q to review it.',
    'message-cancelled': 'Left the commit message form. No commit created.',
    'review-cancelled': 'Commit declined at final review. Staged files retained.',
    'no-path-changes': 'Checked files have no changes. Press C to see changes.',
    'cancelled': 'Cancelled before execution.',
    'network': 'Network error. Check connectivity, DNS and proxy settings.',
    'auth': 'Authentication failed. D opens sign-in in the file browser, K in the repository menu.',
    'rejected': 'Remote rejected the change. Review branch rules and divergence.',
    'dirty': 'Pull requires a clean checkout.',
    'empty': 'No staged changes to commit.',
    'preflight': 'Not run. Check the checkout, branch and required tools.',
    'timeout': 'Timed out. Verify local and remote state before retrying.',
    'verification': 'Command succeeded but verification did not complete. Inspect state before retrying.',
    'interrupted': 'Interrupted. Verify state before retrying.',
    'whitespace': 'Staged whitespace errors. Run git diff --cached --check, edit and stage again.',
    'command': 'Command returned an error. Review the exit code.',
    'unchanged': 'Pull completed. HEAD was already up to date.',
    'updated': 'Pull completed. HEAD changed.',
    'verified': 'Remote branch matches the pushed commit.',
    'reviewed': 'Pending marker cleared after manual review. No operation retried.',
    'none': 'No pending operation.',
    'retained': 'Pending marker retained. Nothing retried.',
}


def reason(app, code):
    app._git_receipt['reason'] = code


def step(app, action, code, write):
    receipt = app._git_receipt
    receipt['steps'].append((action,code))
    if code and action!='whitespace-warning':
        receipt['reason'] = 'command'
    elif write:
        receipt['changed'] = True


@contextmanager
def operation(app, action):
    if vars(app).get('_git_receipt') is not None:
        yield
        return
    receipt = dict(steps=[], changed=False, reason='')
    app._git_receipt = receipt
    outcome = 'success'
    try:
        yield
    except BaseException as exc:
        if isinstance(exc, subprocess.TimeoutExpired):
            outcome, receipt['reason'] = 'unknown', 'timeout'
        elif receipt['reason']=='pending':
            outcome = 'blocked'
        elif receipt['changed']:
            outcome, receipt['reason'] = 'unverified','verification'
        elif any(code for name,code in receipt['steps'] if name!='whitespace-warning'):
            outcome = 'failed'
        elif isinstance(exc, (KeyboardInterrupt, EOFError)):
            outcome, receipt['reason'] = 'unknown','interrupted'
        elif isinstance(exc, ui.Jump):
            outcome, receipt['reason'] = 'cancelled',receipt['reason'] or 'cancelled'
        else:
            outcome = 'blocked'
            receipt['reason'] = receipt['reason'] or 'preflight'
        raise
    finally:
        app._git_receipt = None
        if receipt['reason']=='retained':
            outcome = 'retained'
        label = action.upper()+' | '+outcome.upper()
        message = REASONS.get(receipt['reason'],'')
        app.last_git_result = label
        app.last_git_reason = message
        print('\n'+label, message)
        try:
            app.last_git_log = None
            app.last_git_log = record(app,action,[],summary=(outcome,receipt))
            app.event('git_'+action+'_'+outcome)
            if receipt['reason']:
                app.event('git_'+action+'_reason_'+receipt['reason'])
            log = vars(app).get('log')
            if log and not log.is_symlink() and ui.private(log.parent):
                with log.open('a',encoding='ascii') as stream:
                    print('Result',label,message,file=stream)
                    for name,code in receipt['steps']:
                        print('Step',name,'exit',code,file=stream)
        except OSError:
            print('Could not save the complete log. Check permissions on the user log folder.')


def read_lines(path):
    # Older receipts stored literal backslash-n sequences on one line.
    return [part for line in ui.read_log(path) for part in line.split('\\n')]


def record(app, operation, checks, *, summary=None):
    """Create a separate receipt for each completed observation."""
    rows = [operation]
    if not re.fullmatch('[a-z][a-z0-9_-]{0,63}', operation):
        raise ValueError('Expected a fixed operation code')
    for name, status in checks:
        if not re.fullmatch('[A-Za-z0-9][A-Za-z0-9_.+-]*', name) or status not in RESULTS:
            raise ValueError('Expected a public check name and fixed status')
        rows.append(f'{name} | {status}')
    folder = run_folder(app)
    folder.mkdir(mode=0o700, exist_ok=True)
    if not ui.private(folder):
        raise OSError('Unsafe run directory')
    path = folder / (datetime.now(timezone.utc).strftime('%Y%m%d-%H%M%S-') + secrets.token_hex(6) + '.log')
    if summary:
        outcome, receipt = summary
        rows = [operation.upper()+' | '+outcome.upper(),
                datetime.now(timezone.utc).isoformat(timespec='seconds')]
        if receipt['reason']:
            rows.append(REASONS[receipt['reason']])
        for index,(action,code) in enumerate(receipt['steps'],1):
            if not re.fullmatch('[a-z_-]+',action) or not isinstance(code,int):
                raise ValueError('Invalid step metadata.')
            state = 'warning' if action=='whitespace-warning' else 'passed' if code==0 else 'failed'
            rows.append(f"{index}. {action} | {state} | exit {code}")
        if not receipt['steps'] and receipt['reason']=='pending':
            rows.append('No Git command executed.')
        elif not receipt['steps'] and operation!='review':
            rows.append('No completed Git step recorded.')
        if app.data.get('pending'):
            pending = app.data['pending']
            known = ('pull','push','clone','stage','commit','remote','run','workflow','test-push')
            previous = pending[0] if isinstance(pending,list) and pending and pending[0] in known else 'unknown'
            rows.append('Pending operation: '+previous+'. Use Q before another change.')
    path.touch(mode=0o600, exist_ok=False)
    path.write_text('\n'.join(rows) + '\n', encoding='ascii')
    app.last_git_log = path
    print('Run log', path)
    return path


def history_label(path, default):
    try:
        with path.open('rb') as stream:
            first = stream.readline(96).strip()
        if re.fullmatch(rb'[A-Z_-]+ \| [A-Z]+', first):
            return first.decode('ascii')
    except OSError:
        pass
    return default


def browse(app, latest=False):
    if latest and 'last_git_log' in vars(app) and app.last_git_log is None:
        print('Last result unavailable. Open run history for older runs.')
        return 'Last result unavailable. Open run history for older runs.'
    folder = run_folder(app)
    entries = ui.ordered([(history_label(path,app.slug) if not latest else app.slug, path) for path in folder.iterdir()
                          if re.fullmatch(r'[0-9]{8}-[0-9]{6}-[0-9a-f]{12}\.log', path.name)
                          and not path.is_symlink() and path.is_file()]) if ui.private(folder) else []
    if not entries:
        print('No Git run logs yet.')
        return 'No Git run logs yet.'
    selected = entries[0]
    if latest:
        current = vars(app).get('last_git_log')
        selected = next((row for row in entries if row[1]==current),selected)
    if not latest:
        if ui.VT:
            with ui.screen():
                selected = ui.picker(entries, selected, ui.key, 'Run history')
            if not selected:
                return
        else:
            for number, (_, path) in enumerate(entries, 1):
                print(number, path.name, *read_lines(path)[:1])
            choice = app.ask('Run number or Enter to return')
            if not choice.isdecimal() or len(choice) > 9 or not 1 <= int(choice) <= len(entries):
                return
            selected = entries[int(choice)-1]
    if ui.VT:
        import skill_ai
        with ui.screen():
            while selected:
                _, path = selected
                lines = read_lines(path)

                def ask(cursor):
                    skill_ai.log_session(app.slug, path, lines, cursor)

                command = ui.reader(f'{app.slug} / {path.name}', lines, ui.key, True,
                                    assistant=ask, path=path)
                if command == 'F':
                    selected = ui.picker(entries, selected, ui.key, 'Run history') or selected
                elif command != 'U':
                    break
    else:
        lines = read_lines(selected[1])
        print(selected[1], *lines, sep='\n')
        ui.plain_log_ai(app.slug,selected[1],lines)


def handle(app, action, review, check):
    """Only a fresh, explicit Run invokes the read-only adapter."""
    if action not in {key for key, _, _ in ACTIONS}:
        return False
    try:
        if action == 'G':
            while True:
                choice = app.menu(review, [('B', '<', 'Back'), ('R', '>', 'Run check'),
                                           ('I', '#', 'Run history'), ('L', '?', 'Latest run log')])
                if choice == 'B':
                    break
                if choice == 'R':
                    check(app)
                else:
                    browse(app, choice == 'L')
        else:
            browse(app, action == 'L')
    except OSError:
        print('Check or history unavailable. Verify access before retrying.')
    return True
