# SPDX-License-Identifier: GPL-3.0-only
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock,patch
import mount_repair as m


class Incident(unittest.TestCase):
    def test_incident_export(self):
        with tempfile.TemporaryDirectory() as folder:
            dest=Path(folder).resolve()
            src=dest/"demo.Jenkinsfile"
            src.write_text("args '--mount src=/etc/ssh/ssh_known_hosts'\nssh target")
            self.assertEqual(len(m.audit(dest)),1)
            path=m.export("demo",30,"FAILURE",["masked"],["failed"],"You | sample\nDemo / model\nresult\npassword=fixture",root=dest)
            self.assertEqual(len(list(path.iterdir())),8)
            self.assertEqual(json.loads(next(path.glob("*.json")).read_text())["build"],30)
            self.assertNotIn("fixture",next(path.glob("03*")).read_text())
            self.assertIn("sample",next(path.glob("02*")).read_text())
            self.assertIn("result",next(path.glob("03*")).read_text())

    def test_cancel_export(self):
        with patch("terminal.ask",side_effect=["",""]),patch.object(m,"export") as save:
            m.repair("demo",30,"FAILURE",["masked"],[],Mock(side_effect=["E","0"]))
            save.assert_not_called()

    def test_wrong_build_report(self):
        with tempfile.TemporaryDirectory() as folder:
            f=Path(folder)/"report.md"
            f.write_text("# AI session | jenkins\nBuild #29")
            with patch("terminal.ask",return_value=str(f)),patch.object(m,"export") as save:
                m.repair("demo",30,"FAILURE",["masked"],[],Mock(side_effect=["E","0"]))
                save.assert_not_called()

    def test_single_file_and_guided_handoff(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp).resolve()/"sample.Jenkinsfile"
            path.write_text("image 'team/agent:1'\nargs '-u root:ci --mount src="+m.PATH+
                            "'\nssh svc@deploy.example.test hostname\nsecret=never-copy")
            hints = {"host":"deploy.example.test","image":"team/agent:1","user":"root:ci"}
            self.assertEqual(m.scan(path)[0][1], hints)
            self.assertEqual(m.audit(path), m.audit(path.parent))
            with patch.object(m.ui,"VT",False), patch.object(m,"launch_guide") as start, \
                 patch("terminal.ask",side_effect=[str(path)]):
                m.repair("sample",1,"FAILURE",[],[],Mock(side_effect=["A","0","V","A","C","0"]))
            start.assert_called_once_with(hints)

    def test_cancel_and_restore_handoff(self):
        with patch("terminal.ask",return_value="B"), patch("runtime.open_setup") as start:
            m.repair("sample",1,"FAILURE",[],[],Mock(side_effect=["G","0","0"]))
            start.assert_not_called()
            with patch.dict(m.os.environ, {"SKILL_BIND_HINTS":"previous"}):
                start.side_effect=OSError
                with self.assertRaises(OSError):
                    m.launch_guide({})
                self.assertEqual(m.os.environ["SKILL_BIND_HINTS"],"previous")

    def test_exact_job_discovery_rejects_duplicates(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp).resolve()
            for repo in ("one","two"):
                folder=root/repo
                (folder/".git").mkdir(parents=True)
                (folder/"demo.Jenkinsfile").write_text("args "+m.PATH+"\nssh service@demo.test ")
                found=m.discover_job("folder/demo",root)
                if repo=="one":
                    self.assertEqual(found[1][0][1]["host"],"demo.test")
                else:
                    self.assertIsNone(found)
            self.assertIsNone(m.discover_job("bad*job",root))

    def test_workstation_lookup_unavailable(self):
        with patch.object(m.Path,"is_file",side_effect=PermissionError), patch.object(m.subprocess,"run") as run:
            self.assertIsNone(m.workstation_pin("demo.test"))
            run.assert_not_called()

    def test_auto_guide_skips_inaccessible_sibling(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp).resolve()
            folder=root/"pipeline"
            (folder/".git").mkdir(parents=True)
            (folder/"demo.Jenkinsfile").write_text("args "+m.PATH+"\nssh svc@demo.test echo")
            locked=Mock()
            locked.name="restricted"
            locked.is_dir.side_effect=PermissionError
            with patch.object(Path,"iterdir",return_value=iter([locked,folder])):
                found=m.discover_job("demo",root)
            with patch.object(m,"discover_job",return_value=found), patch.object(m,"launch_guide") as launch, \
                    patch("terminal.ask",side_effect=["",""]):
                m.repair("demo",1,"FAILURE",[],[],Mock(side_effect=["G","C","0"]))
                launch.assert_called_once_with({"host":"demo.test"})

    def test_pin_is_optional_and_not_saved(self):
        fp="SHA256:"+"+"*43
        hints={"host":"demo.test"}
        with patch.object(m,"workstation_pin",return_value=fp), patch("runtime.open_setup") as start:
            seen=[]
            start.side_effect=lambda _:seen.append(json.loads(m.os.environ["SKILL_BIND_HINTS"]))
            for key in ("C","P"):
                m.launch_guide(m.guide_options(("demo.Jenkinsfile",hints),Mock(return_value=key)))
            self.assertEqual(seen,[{"host":"demo.test"},{"host":"demo.test","fingerprint":fp}])
            self.assertNotIn("fingerprint",hints)

    def test_file_picker_pages_and_cancel_preserve_selection(self):
        rows=[(f"file{i}.Jenkinsfile",{"host":f"server{i}"}) for i in range(13)]
        with patch("terminal.ask", side_effect=AssertionError("No numeric prompt")):
            self.assertEqual(m.review(rows,"demo",33,Mock(side_effect=["N","C"])),rows[12])
            with patch.object(m,"discover_job",return_value=("demo.Jenkinsfile",[rows[0]])), \
                 patch.object(m,"launch_guide") as start, patch.object(m,"workstation_pin",return_value=None):
                m.repair("demo",33,"FAILURE",[],[],Mock(side_effect=["G","0","V","0","G","C","0"]))
                start.assert_called_once_with(rows[0][1])

    def test_guide_help_and_manual_choice(self):
        with patch.object(m.ui,"show_help") as help_view, patch.object(m,"workstation_pin",return_value="pin"):
            self.assertEqual(m.guide_options(("file",{"host":"demo.test"}),Mock(side_effect=["H","M"])),{})
            help_view.assert_called_once()
