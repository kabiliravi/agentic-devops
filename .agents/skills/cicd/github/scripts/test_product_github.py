"""Fake gh responses only. Never authenticate or create real resources."""
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import Mock, patch
import product_github as api


class AdminTests(unittest.TestCase):
    def setUp(self):
        self.p = dict(owner='example',product='builder',project='MVP 1',visibility='private',
                      license='Undecided',mode='GitHub only',
                      stack={'Planning':'GitHub Projects','CI/CD':'GitHub Actions','Source control':'GitHub Free',
                             'Feature tracking':'GitHub Issues','Issue tracking':'GitHub Issues'})
        self.ui = Mock()
        self.items = [dict(title='Demo',kind='feature',tracker='GitHub Issues')]
    @patch('product_github.time.sleep')
    @patch('product_github.gh')
    def test_delayed_board(self,gh,sleep):
        urls = ['https://github.com/example/builder/issues/'+str(n) for n in (1,2)]
        items = self.items+[dict(kind='issue',title='Test')]
        issues = [dict(title='['+item['kind']+'] '+item['title'],html_url=url) for item,url in zip(items,urls)]
        gh.side_effect=[[issues],{'items':[]},{},{},{'items':[]},
                        {'items':[{'content':{'url':url}} for url in urls]}]
        api.work(self.p,items,5,True)
        self.assertEqual(sum('item-add' in c.args for c in gh.call_args_list),2)
        sleep.assert_called_once_with(1)



    def test_visibility_guard(self):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d)/'product.json'
            def write():
                path.write_text(json.dumps(dict(plan=self.p,items=self.items,schema=1)))
            write()
            self.assertEqual(api.load(path),(self.p,self.items))
            self.p.update(visibility='public',license='Proprietary EULA')
            write()
            with self.assertRaises(ValueError):
                api.load(path)

    @patch.object(api,'gh')
    def test_existing_repository_needs_no_projects_permission(self,gh):
        existing = dict(full_name='example/builder',visibility='private',archived=False,
                        has_issues=True,default_branch='main')
        gh.side_effect=[{'login':'operator'},existing]
        self.assertEqual(api.execute(self.p,[],'A',self.ui),existing)
        self.assertEqual(gh.call_count,2)
        self.ui.ask.assert_not_called()

    @patch.object(api,'gh')
    def test_cancel_and_create(self,gh):
        self.ui.ask.return_value=''
        gh.side_effect=[{'login':'operator'},None]
        api.execute(self.p,[],'A',self.ui)
        self.assertEqual(gh.call_count,2)
        self.ui.ask.return_value='A example/builder'
        gh.side_effect=[{'login':'operator'},None,{'login':'operator'},'',
                        dict(full_name='example/builder',visibility='private',archived=False,has_issues=True),
                        dict(type='file',encoding='base64',content='YWJj')]
        api.execute(self.p,[],'A',self.ui)
        self.assertIn('--private',gh.call_args_list[-3].args)
        self.ui.event.assert_called_with('product_verified')

    @patch.object(api,'gh')
    def test_sync_twice(self,gh):
        obj=dict(number=1,title='[feature] Demo',html_url='https://github.com/example/builder/issues/1')
        board={'items':[{'content':{'url':obj['html_url']}}]}
        gh.side_effect=[[[]],{'items':[]},obj,obj,{},board,[[obj]],board]
        for _ in range(2):
            api.work(self.p,self.items,1,True)
        self.assertEqual(sum('item-add' in c.args for c in gh.call_args_list),1)
        self.assertEqual(sum('payload' in c.kwargs for c in gh.call_args_list),1)

    @patch.object(api,'gh')
    def test_ambiguous_project(self,gh):
        gh.return_value={'projects':[{'title':'MVP 1'},{'title':'mvp 1'}]}
        with self.assertRaises(ValueError):
            api.project('example','MVP 1')

    @patch.object(api,'gh')
    def test_project_and_link(self,gh):
        repo = dict(full_name='example/builder',visibility='private',archived=False,has_issues=True,id=2)
        new = dict(title='MVP 1',number=7,public=False)
        user = {'login':'user'}
        def result(nodes):
            return {'data':{'repository':{'projectsV2':{'pageInfo':{'hasNextPage':False},'nodes':nodes}}}}
        gh.side_effect=[user,repo,{'projects':[]},user,repo,new,{'projects':[new]},result([]),'',
                        result([{'number':7,'owner':{'login':'example'}}])]
        self.ui.ask.return_value='B example/builder'
        api.execute(self.p,[],'B',self.ui)
        self.ui.event.assert_called_with('product_verified')

    @patch.object(api.console,'show_help')
    @patch.object(api,'gh')
    def test_no_replacement(self,gh,_viewer):
        repo = dict(full_name='example/builder',visibility='private',archived=False,has_issues=True,id=2)
        gh.side_effect=[{'login':'operator'},repo,dict(type='file',encoding='base64',content='YWJj')]
        with self.assertRaisesRegex(ValueError,'differs'):
            api.execute(self.p,[],'D',self.ui)
        self.ui.ask.assert_not_called()


if __name__=='__main__':
    unittest.main()
