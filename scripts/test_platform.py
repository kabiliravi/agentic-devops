"""Offline acceptance tests for both catalogs. No model or cloud credentials required."""
import json
import os
import re
import sqlite3
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from xml.etree import ElementTree as ET

import platform_services as service
import wiki_links as wiki
import quality_gate
import enterprise_ai as lab
import skill_ai

ROOT=wiki.ROOT
SKILLS=ROOT/".agents/skills"


class Platform(unittest.TestCase):
    def test_guided_catalog(self):
        import catalog
        for folder in catalog.catalog():
            with self.subTest(skill=folder.name), patch.object(catalog.ui, "TTY", True), patch.object(
                    catalog.ui, "menu_key", side_effect=["D", "P", "N", "A", "O", "X"]), patch.object(
                    catalog, "open_skill") as launch, patch.object(skill_ai, "help_session") as assistant:
                catalog.walkthrough(folder)
                launch.assert_called_once_with(folder)
                self.assertTrue(assistant.call_args.kwargs["evidence"].startswith("Guide step 2:"))
                page = (folder/"README.md").read_text("utf8")
                self.assertIn("LangGraph", page)
                self.assertIn("LangChain", page)
                self.assertIn("README.md#guided-operations-and-ai", (folder/"SKILL.md").read_text("utf8"))

    def test_local_models(self):
        with patch("http.client.HTTPConnection") as connection:
            client = connection.return_value
            response = client.getresponse.return_value
            response.status = 200
            response.read.return_value = b'{"data":[{"id":"demo:7b"},{"id":"demo:7b"},{"id":"bad id"}]}'
            self.assertEqual(skill_ai.local_models("11434"), ["demo:7b"])
            response.status = 302
            self.assertEqual(skill_ai.local_models("11434"), [])
            self.assertEqual(client.request.call_count, 2)
            missing = unittest.mock.Mock(status=404)
            response.status = 200
            response.read.return_value = b'{"models":[{"name":"demo:latest"}]}'
            client.getresponse.side_effect = [missing, response]
            self.assertEqual(skill_ai.local_models("11434"), ["demo:latest"])
            client.request.assert_called_with("GET", "/api/tags")

    def test_local_picker(self):
        with patch.object(skill_ai, "local_models", side_effect=[[], ["demo:7b"]]), patch(
                "builtins.input", side_effect=["", "", "?", "R", "1"]):
            self.assertEqual(skill_ai.local_picker(), ("11434", "demo:7b"))
        with patch.object(skill_ai, "local_models", return_value=[]), patch(
                "builtins.input", side_effect=["", "P", "8080", "M", "custom"]):
            self.assertEqual(skill_ai.local_picker(), ("8080", "custom"))
        with patch.object(skill_ai, "local_models", return_value=[]), patch(
                "builtins.input", side_effect=["L", "", "Q", ""]):
            skill_ai.run("demo", SKILLS)

    def test_index(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder=Path(tmp).resolve()
            source=folder/"SKILL.md"
            source.write_text("uniquealpha uniquebeta")
            with patch.object(lab,"ROOT",folder), patch.object(lab,"state",return_value=folder):
                db=lab.connect()
                self.assertTrue(lab.retrieve(db,"uniquealpha"))
                self.assertFalse(lab.retrieve(db,"xyznonexistent"))
                db.close()
                source.write_text("billing export")
                db=lab.connect()
                self.assertFalse(lab.retrieve(db,"uniquealpha"))
                self.assertIn("[S1]",lab.workflow(db,"billing"))
                db.close()
                source.unlink()
                with self.assertRaises(ValueError):
                    lab.connect()

    def test_remote_state(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(lab,"ROOT",Path(tmp).resolve()), patch.dict(os.environ,SKILL_REMOTE_STAGE="1"):
            self.assertEqual(lab.state().parent,Path(tmp).resolve())

    def test_chunks(self):
        self.assertEqual([len(c.split()) for c in lab.chunks("abc "*60,32,8)],[32,32,12])
        with self.assertRaises(ValueError):
            list(lab.chunks("abc",32,20))
        db=sqlite3.connect(":memory:")
        self.addCleanup(db.close)
        lab.index(db)
        cases=json.loads((SKILLS/"common/retrieval_cases.json").read_text())
        for mode in ["vector","keyword","hybrid"]:
            results=lab.retrieve(db,cases[0][0],mode=mode)
            self.assertTrue(results)
            self.assertLessEqual(len(lab.assemble(results,300)),300)
        db.execute("UPDATE settings SET dim=2")
        with self.assertRaises(ValueError):
            lab.retrieve(db,"example")

    def test_gate(self):
        rows=json.loads((ROOT/"docs/graded-example.json").read_text())
        sample=rows["candidate"]
        sample[0].update(grounded=False,privacy_pass=False,usd=100)
        self.assertEqual(quality_gate.compare(rows["baseline"],sample)["review"], ["grounded","total_usd","privacy"])

    def test_service(self):
        with patch.dict(os.environ,SKILL_SERVICE_TOKEN="d"*28):
            self.assertFalse(service.authorized("Bearer x"))
            self.assertTrue(service.authorized("Bearer "+"d"*28))
        with self.assertRaises(ValueError):
            service.query(b'{"question":"a","file":"outside"}')
        question=json.loads((SKILLS/"common/retrieval_cases.json").read_text())[0][0]
        with tempfile.TemporaryDirectory() as tmp, patch.object(lab,"state",return_value=Path(tmp)):
            self.assertIn("[S1]",json.loads(service.query(json.dumps({"question":question})))["sources"])

    def test_destinations(self):
        for resource in ["evil.org","x/localhost","malicious@other"]:
            with self.assertRaises(ValueError):
                skill_ai.endpoint("Z",resource)
        self.assertEqual(skill_ai.endpoint("F","acme"),"https://acme.services.ai.azure.com/openai/v1/")
        self.assertTrue(skill_ai.endpoint("L","8000").startswith("http://127.0.0.1:"))

    def test_wiki_clone(self):
        with tempfile.TemporaryDirectory() as tmp:
            clone=Path(tmp)
            repo="kabiliravi/"+ROOT.name
            subprocess.run(["git","init","-q",tmp],check=True)
            subprocess.run(["git","-C",tmp,"remote","add","origin","https://github.com/"+repo+".wiki.git"],check=True)
            home=clone/"Home.md"
            home.write_text("# Private notes\n")
            with patch.object(sys,"argv",["wiki_links","--repo",repo,"--wiki",tmp]):
                wiki.main()
                before=home.read_bytes()
                pages=wiki.guides()
                generated=list(clone.glob("Guide-*.md"))
                self.assertEqual(len(generated),len(pages))
                snapshot={path:path.read_bytes() for path in generated}
                for path in generated:
                    self.assertIn(("/wiki/"+path.stem+")").encode(),before)
                    self.assertTrue(snapshot[path].startswith(wiki.MARKER.encode()))
                overview=(clone/"Guide-Overview.md").read_text("utf8")
                self.assertNotIn("](LICENSE)",overview)
                self.assertIn("/wiki/Guide-AI-platform",overview)
                self.assertIn("raw.githubusercontent.com/",(clone/"Guide-AI-platform.md").read_text("utf8"))
                manual=clone/"Guide-Notes.md"
                manual.write_text("# My notes")
                stale=clone/"Guide-Retired.md"
                stale.write_text(wiki.MARKER+"old/README.md -->")
                wiki.main()
                self.assertTrue(manual.exists())
                self.assertFalse(stale.exists())
                self.assertEqual(snapshot,{path:path.read_bytes() for path in generated})
                wiki.main()
                self.assertEqual(before,home.read_bytes())
                self.assertTrue(before.startswith(b"# Private notes"))
                self.assertEqual(before.count(b"assets/workflow.png"),len(list(SKILLS.rglob("SKILL.md"))))
            with self.assertRaises(ValueError):
                wiki.merge(wiki.START,"data")

    def test_illustrations(self):
        books=[ROOT/"docs/diagrams/platform.drawio"]
        for leaf in SKILLS.rglob("SKILL.md"):
            books.append(leaf.parent/"assets/workflow.drawio")
            for script in ("enterprise_ai.py","skill_ai.py","assistant.py","ai_sources.py"):
                self.assertEqual((leaf.parent/"scripts"/script).read_text("utf8"),(SKILLS/"common"/script).read_text("utf8"))
        for book in books:
            guide=book.parents[1]/"README.md"
            text=guide.read_text("utf8")
            self.assertIn(book.name,text)
            for diagram in ET.parse(book).getroot():
                image=book.with_name((diagram.get("id") if book.stem=="platform" else "workflow")+".png")
                self.assertEqual(image.read_bytes()[:8],b"\x89PNG\r\n\x1a\n")
                self.assertIn(image.name,text)
                self.assertEqual(len(diagram.findall(".//mxCell[@edge='1']")),5)


if __name__=="__main__":
    unittest.main()
