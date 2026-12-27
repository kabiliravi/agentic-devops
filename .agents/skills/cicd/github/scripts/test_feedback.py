"""Offline contract tests. No real credentials, providers or trackers."""
import unittest
from unittest.mock import Mock, patch
import issue_api as api
import feedback
import skill_ai
import text_editor


class FeedbackTests(unittest.TestCase):
    @patch('issue_api.gh')
    def test_duplicate(self,gh):
        gh.side_effect=[dict(login='a'),dict(full_name='a/r',has_issues=True,archived=False,visibility='public'),
                        [[],[dict(title='REVIEW',html_url='existing')]]]
        self.assertIsNone(api.github_review('a/r','review'))
        self.assertFalse(any(c.kwargs for c in gh.call_args_list))

    @patch('issue_api.gh')
    def test_github(self,gh):
        gh.side_effect=[dict(login='a'),dict(number=3),dict(title='T',number=3,body='B')]
        self.assertEqual(api.create('G','a/r','T','B',user='a'),'https://github.com/a/r/issues/3')
        self.assertEqual(gh.call_args_list[1].kwargs['payload'],dict(title='T',body='B'))

    @patch('issue_api.call')
    def test_cloud_contracts(self,call):
        for code,dest,created,row in [
            ('J','example/APP/1',{'key':'APP-1'},{'fields':{'summary':'T'}}),
            ('D','org/project/User Story',{'id':1},{'fields':{'System.Title':'T'}}),
            ('O','123/456',{'issues':[{'id':1}]},{'issues':[{'name':'T'}]}),
            ('L','123',{'iid':1},{'title':'T'}),
            ('T','abc',{'id':'t'},{'name':'T'}),
            ('A','123',{'data':{'gid':'2'}},{'data':{'name':'T'}}),
            ('C','1',{'id':2},{'name':'T'}),
            ('N','team',{'data':{'issueCreate':{'success':True,'issue':{'id':'x'}}}},
             {'data':{'issue':{'id':'x','title':'T','url':'url'}}})]:
            with self.subTest(code=code):
                call.reset_mock()
                call.side_effect=[created,row]
                self.assertTrue(api.create(code,dest,'T','B','fixture','account'))
                self.assertEqual(call.call_count,2)
                for args in call.call_args_list:
                    self.assertNotIn('fixture',args.args[0])

    @patch('feedback.console.show_help')
    @patch('feedback.github_review',return_value='a')
    @patch('feedback.create')
    def test_approval_and_partial(self,create,review,viewer):
        ui=Mock()
        ui.ask.return_value=''
        self.assertFalse(feedback.publish(ui,'G','a/r','T','B'))
        create.assert_not_called()
        ui.ask.return_value='CREATE'
        create.side_effect=TimeoutError()
        with self.assertRaises(TimeoutError):
            feedback.publish(ui,'G','a/r','T','B')
        ui.remember.assert_called_once_with('issue_pending','yes')

    def test_reject_host(self):
        with self.assertRaises(ValueError):
            api.validate('J','fake.host/key/1')

    @patch('skill_ai.help_ui')
    @patch('skill_ai.run',return_value='new')
    @patch('builtins.input',side_effect=['rewrite','R'])
    def test_selection_and_undo(self,ask,run,viewer):
        b=text_editor.Buffer('One old')
        b.anchor=4
        text_editor.assist(b,'notes')
        self.assertEqual(run.call_args.kwargs['composition'],('rewrite','old'))
        self.assertEqual(b.text,'One new')
        b.press('\x1a',10)
        self.assertEqual(b.text,'One old')

    @patch('skill_ai.interpreter',return_value='python')
    @patch('skill_vault.Vault')
    @patch('skill_ai.request')
    @patch('builtins.input',side_effect=['O','',''])
    def test_composition_requires_send(self,ask,request,vault,interpreter):
        vault.return_value.choose.return_value=('account','fixture')
        with patch.object(skill_ai.help_ui(),'TTY',False), patch.object(skill_ai,'discover',return_value=[{'id':'gpt-5-mini'}]):
            self.assertIsNone(skill_ai.run('editor',None,composition=('rewrite','text')))
        request.assert_not_called()


if __name__=='__main__':
    unittest.main()
