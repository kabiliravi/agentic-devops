"""Interactive intake, analysis, review and creation. No automatic uploads."""
import subprocess
from pathlib import Path
from runtime import ui as console, Jump
from issue_api import TARGETS, check, validate, create, github_review
from skill_vault import Vault
from text_editor import clean

DEFAULT='kabiliravi/agentic-sdlc-skill-pack'


def template():
    return """## Problem statement

Describe the unmet need and who is affected.

## Analysis

Separate observed behavior, evidence, assumptions and open questions.

## Proposed solution

Describe the change, dependencies, alternatives and rollback.

## Verification

- [ ] Define a reproducible example and expected result.
- [ ] Cover failure and recovery.
"""


def publish(ui,code,target,title,body):
    check(title and body.strip() and len(title)<=240,'Enter a title up to 240 characters and a nonempty body.')
    validate(code,target)
    check(body.strip()!=template().strip() and not body.startswith(template().strip()+'\n\n'),
          'Use A to analyze or E to replace the example instructions before publishing.')
    name=TARGETS[code][0]
    console.show_help(name+' / '+target,title+'\n\n'+body)
    user=token=''
    if code=='G':
        user=github_review(target,title)
        if not user:
            return False
    else:
        print('Check the destination for existing items before creating. The API may notify members.')
        vault=Vault(name+' issue access',target,input)
        saved=vault.choose()
        if saved:
            user,token=saved
        else:
            user=ui.ask('Atlassian email') if code=='J' else ui.ask('Trello API key',secret=True) if code=='T' else 'api'
            token=ui.ask(name+' token',secret=True)
            if not user or not token:
                return False
    print('Publish to',name,target,'|',title,'| Confirm attribution, privacy and notifications.')
    if ui.ask('Type CREATE to publish this issue')!='CREATE':
        return False
    ui.remember('issue_pending','yes')
    ui.event('issue_pending')
    result=create(code,target,title,body,token,user)
    ui.remember('issue_pending','')
    ui.event('issue_verified')
    print('Created and verified',clean(str(result)))
    if code!='G':
        vault.verified(user,token)
    return True


def wizard(ui):
    code,target='G',DEFAULT
    title=body=original=''
    base=next((p for p in Path(__file__).resolve().parents if p.name=='.agents'),None)
    drafts=(base.parent if base else Path.cwd())/'issues'
    if base and base.parent.name=='agentic-devops':
        drafts=base.parent.parent/'agentic-sdlc-skill-pack/issues'
    while True:
        try:
            if ui.data.get('issue_pending'):
                print('Previous creation uncertain. Check the tracker before retrying.')
                if ui.ask('Type CHECKED after reconciliation')!='CHECKED':
                    return []
                ui.remember('issue_pending','')
            print(TARGETS[code][0],target,'|',title or 'Start with F or M','| Draft stays in memory')
            action=ui.menu('Feedback to issue',[
                ('F','>','Capture feedback and start a new issue'),
                ('M','>','Load a Markdown issue draft'),
                ('A','>','Analyze feedback with AI and review'),
                ('E','>','Edit analysis or issue body | Ctrl+E AI'),
                ('N','>','Edit title'),('D','>','Choose tracker and destination'),
                ('P','>','Preview complete issue'),('C','>','Review and create via API'),
                ('0','<','Return')])
            if action=='0':
                return []
            if action in ('F','M') and body and ui.ask('Type NEW to replace the in-memory draft')!='NEW':
                continue
            if action=='F':
                author=ui.ask('1/4 Reviewer or anonymous label') or 'Anonymous'
                source=ui.ask('2/4 Source or post URL')
                comment=ui.edit('3/4 Original feedback | Ctrl+O accept',limit=12000)
                check(comment.strip(),'Feedback required.')
                newtitle=ui.ask('4/4 Issue title')
                original='## Original feedback\n\n'+author+' · '+source+'\n\n'+'\n'.join('> '+v for v in comment.split('\n'))
                title,body=newtitle,template()
                print('A generates analysis. E edits it. Original remains separate.')
            elif action=='M':
                print('Suggested folder',drafts)
                for file in sorted(drafts.glob('*.md')):
                    print(file.name)
                name=ui.ask('Markdown path or ten-digit ID')
                if name.isdigit() and len(name)==10:
                    found=list(drafts.glob(name+'-*.md'))
                    check(len(found)==1,'Choose a unique Markdown file.')
                    path=found[0]
                elif not name:
                    continue
                else:
                    path=Path(name).expanduser()
                check(path.suffix.lower()=='.md' and path.is_file() and path.stat().st_size<=250000,'Select a small Markdown file.')
                head,_,content=clean(path.read_text(encoding='utf-8-sig')).partition('\n')
                check(head.startswith('# ') and content.strip() and len(content)<=60000,'Use a # title and a body up to 60000 characters.')
                title,body,original=head[2:].strip(),content.strip(),''
            elif action=='D':
                selected=ui.menu('Issue destination',[(k,'>',v[0]) for k,v in TARGETS.items()]+[('0','<','Return')])
                if selected=='0':
                    continue
                dest=ui.ask(TARGETS[selected][1],default=target if selected==code else DEFAULT if selected=='G' else '')
                validate(selected,dest)
                code,target=selected,dest
            elif action=='N':
                title=ui.ask('Issue title',default=title)
            elif action=='E':
                body=ui.edit('Issue Markdown | Ctrl+E AI | Ctrl+O accept',body,60000)
            elif action=='A':
                import skill_ai
                check(original or body,'Capture feedback or load Markdown first.')
                reply=skill_ai.run('feedback-issue-management',None,composition=(
                    'Draft issue Markdown without a title. Start with the problem, assess validity and evidence, propose detailed steps, Mermaid flow, tests, rollback and acceptance checklist. Avoid invented facts. '+('Do not repeat the separately preserved quote.' if original else 'Preserve original quotes verbatim.'),
                    title+'\n'+original+'\n'+body))
                if reply and len(reply)<=60000:
                    proposed=ui.edit('Review AI analysis | Ctrl+X discard',reply,60000)
                    if ui.ask('Type APPLY to replace current analysis')=='APPLY':
                        body=proposed
            elif action in ('P','C'):
                full=body+('\n\n'+original if original else '')
                if action=='P':
                    console.show_help(title,full)
                elif publish(ui,code,target,title,full):
                    title=body=original=''
        except Jump as exc:
            if 'BACK' not in str(exc):
                raise
        except (OSError,KeyError,IndexError,AttributeError,TypeError,ValueError,subprocess.SubprocessError) as exc:
            print(str(exc) if type(exc)==ValueError else 'Check file, SDK, authentication, network and remote result. Draft retained.')
