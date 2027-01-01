"""Offline end-to-end menu tests. Cloud commands use mocked adapters only."""
import importlib.util
import io
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import Mock, patch
import zipfile

import catalog
import target

ROOT = catalog.ROOT
LEAVES = {p.name:p for p in catalog.catalog()}


class Workflows(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.tmp = Path(temp.name).resolve()
        self.env = dict(os.environ, USERPROFILE=temp.name, HOME=temp.name,
                        TMP=temp.name, TEMP=temp.name, TMPDIR=temp.name, PYTHONUTF8='1')
        self.env.pop('SKILL_JENKINS_HOST',None)

    def invoke(self, path, keys):
        result = subprocess.run([sys.executable,'-B',str(path)],cwd=self.tmp,
                                env=self.env,input='\n'.join(keys)+'\n',timeout=20,
                                capture_output=True,text=True,encoding='utf8')
        self.assertEqual(result.returncode,0,result.stderr)
        self.assertNotIn('Traceback',result.stderr)
        self.assertNotIn('Check input, permissions',result.stdout)
        return result.stdout

    def cli(self, slug, *keys):
        return self.invoke(LEAVES[slug]/'scripts/cli.py',['L',*keys,'X'])

    def test_git_entry_routes(self):
        for answers, expected in [
                (['1','T'], 'GitHub tools /'),
                (['2','T'], 'GitLab CI'),
                (['3','T'], 'Bitbucket Cloud / Repository access'),
                (['T'], 'Select repository')]:
            with self.subTest(route=answers):
                self.assertIn(expected,self.cli('github',*answers))

    def test_nested_navigation(self):
        leaf = ROOT/'data'/'nosql'/'mongodb'
        self.assertEqual(catalog.children(ROOT,[leaf]),[ROOT/'data'])
        self.assertEqual(catalog.children(leaf.parent,[leaf]),[ROOT/'data',leaf])
        result = self.invoke(ROOT/'common/catalog.py',['A','A','X'])
        self.assertEqual(result.count('Skills / cicd /'),1)
        self.assertEqual(result.count('] ..'),1)
        self.assertNotIn('CLI  ',result)
        self.assertIn('] git',result)

    def test_every_child_returns(self):
        visible = catalog.menu_items(catalog.catalog())
        for index,leaf in enumerate(visible):
            with self.subTest(name=leaf.name):
                folder = ROOT
                keys = []
                for part in leaf.relative_to(ROOT).parts:
                    entry = folder/part
                    keys.append(catalog.KEYS[catalog.children(folder,visible).index(entry)])
                    folder = entry
                result = self.invoke(ROOT/'common/catalog.py',keys+['X','X'])
                self.assertIn('Opening '+catalog.display_name(leaf),result)
                self.assertGreaterEqual(result.count('Skills / '+leaf.parent.relative_to(ROOT).as_posix()),2)
                self.assertNotIn('Child exited with status',result)

    def test_every_new_menu_and_remote_bundle(self):
        for name,leaf in LEAVES.items():
            if not (leaf/'scripts/operations.py').exists():
                continue
            with self.subTest(name=name):
                self.assertEqual((leaf/'scripts/operations.py').read_text('utf8'),
                                 (ROOT/'common/operations.py').read_text('utf8'))
                output = self.cli(name,'1','T','D','Z') if name == 'github' else self.cli(name,'D','Z')
                for expected in ('[A]', '[B]', 'Local host','READ ONLY'):
                    self.assertIn(expected,output)
                with zipfile.ZipFile(io.BytesIO(target.bundle(leaf))) as z:
                    self.assertIn('scripts/operations.py',z.namelist())
                    self.assertIn('references/plan.md',z.namelist())
                    self.assertFalse(any(path.endswith('.log') for path in z.namelist()))

    def test_static_reviews_and_export(self):
        def fixture(relative,text):
            f = self.tmp/relative
            f.parent.mkdir(exist_ok=True,parents=True)
            f.write_text(text,encoding='utf8')
            return str(f)
        root = str(self.tmp)
        fixture('Dockerfile','FROM alpine\nUSER root\n')
        fixture('main.tf','terraform {}\n')
        fixture('.github/workflows/example.yml','on: pull_request_target\n')
        fixture('docs/wiki/Home.md','# Home\n')
        ci = fixture('.gitlab-ci.yml','workflow:\n  rules:\n  - when: manual\n')
        hosts = fixture('hosts.ini','[servers]\napp ansible_password=secret-example\n')
        report = fixture('report.json',json.dumps({'Results':[{'Secrets':[
            {'Severity':'HIGH','Match':'secret-example'}]}]}))
        encrypted = fixture('example.yml','sops:\n x: ENC[AES256_GCM,example]\n')
        for name,keys,hint in [
            ('github',['1','T','A',root],'pull_request_target: 1'),
            ('github',['1','T','W','A',root],'Home page detected'),
            ('github',['2','T','B',ci],'Manual gate mentioned'),
            ('docker-build',['A',root],'Review final USER'),
            ('ansible-config',['A',hosts],'Host entries: 1'),
            ('terraform-opentofu',['A',root],'Configuration files: 1'),
            ('local-dev-env',['A',root],'Dockerfile'),
            ('monitoring-logging',['A','1000','6','99.5'],'Over budget.'),
            ('onprem-provisioning',['A','24','4','32','8','100','10','25'],'3 VMs'),
            ('secrets-management',['B',encrypted],'Encrypted value markers: 1'),
            ('infra-security-scanning',['A',report,'G',root,'SAVE'],'HIGH: 1')]:
            with self.subTest(name=name):
                out = self.cli(name,*keys)
                self.assertIn(hint,out)
                self.assertNotIn('secret-example',out)
        result = next(self.tmp.glob('infra-security-scanning-*.json'))
        self.assertNotIn('secret-example',result.read_text())
        self.assertEqual(json.loads(result.read_text())['skill'],'infra-security-scanning')

    def test_scaffold_cancel_then_create(self):
        answers = ['1','T','B','1','example','demo','Example service',str(self.tmp)]
        self.cli('github',*answers,'')
        self.assertFalse((self.tmp/'demo').exists())
        self.cli('github',*answers,'CREATE')
        self.assertTrue((self.tmp/'demo/README.md').is_file())

    def test_standalone(self):
        leaf = self.tmp/'copied'
        shutil.copytree(LEAVES['monitoring-logging'],leaf)
        result = self.invoke(leaf/'scripts/cli.py',['L','A','100','0','99','X'])
        self.assertIn('Within budget',result)

    def module(self,slug):
        path = LEAVES[slug]/'scripts/cli.py'
        spec = importlib.util.spec_from_file_location('test_adapter',path)
        mod = importlib.util.module_from_spec(spec)
        with patch.object(sys,'path',[str(path.parent),*sys.path]):
            spec.loader.exec_module(mod)
        return mod

    def test_scope_checks(self):
        from unittest.mock import patch
        for name,inputs,results in [
            ('aws-infra',['123456789012','us-east-1'],{'output':'999999999999'}),
            ('gcp-infra',['my-project'],{'data':{'projectId':'other'}}),
            ('azure-infra',['1'*8+'-1111-1111-1111-'+'1'*12]*2,{'data':{'id':'other'}}),
            ('kubernetes-ops',['dev','example'],{'output':'other'}),
            ('docker-build',['dev','app:v1'],{'output':'other'})]:
            mod = self.module(name)
            ui = Mock()
            ui.ask.side_effect = inputs
            with patch.object(mod,'output',return_value=results.get('output')) as out, \
                    patch.object(mod,'data',return_value=results.get('data')) as data, \
                    self.assertRaises(sys.modules['operations'].Problem):
                mod.second(ui)
            self.assertEqual(out.call_count+data.call_count,1)

    def test_systemd(self):
        mod = self.module('linux-server-admin')
        ui = Mock()
        ui.ask.return_value = 'demo.service'
        with patch('platform.system',return_value='Linux'), \
                patch.object(mod,'output',return_value='LoadState=loaded\nActiveState=active\nSubState=running'):
            self.assertIn('ActiveState=active',mod.second(ui))
