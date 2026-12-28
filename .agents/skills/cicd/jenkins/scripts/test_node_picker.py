# SPDX-License-Identifier: GPL-3.0-only
# Copyright (C) 2026 Nasim Kabiliravi for his original contributions.
import unittest
from unittest.mock import Mock, patch

import node_picker as picker
from controller import Problem
from requirements_check import Report, console


def node(name,*labels,os="Linux",**kw):
    return dict(displayName=name,assignedLabels=[{"name":x} for x in labels],
                monitorData={"hudson.node_monitors.ArchitectureMonitor":os},
                **{"offline":False,"numExecutors":1,**kw})


class NodePicker(unittest.TestCase):
    def test_selected_build(self):
        report=Report()
        console(report,"[Pipeline] node"+chr(10)+"Running on Jenkins in /var/lib/jenkins/workspace/demo")
        client=Mock()
        client.read.return_value={"computer":[node("agent","agent","linux"),
                                             node("Built-In Node","built-in","linux")]}
        with patch.object(picker,"menu",return_value="A") as ui:
            self.assertEqual(picker.choose(client,report,True),"built-in")
            self.assertIn("Recommended",ui.call_args.args[1]["A"])
        client.read.assert_called_once_with("computer/",picker.TREE)

    def test_unavailable(self):
        rows=[node("a","pool"),node("b","pool",offline=True),node("c","c",numExecutors=0),
              node("win","win",os="Windows"),node("other","abc'bad")]
        self.assertFalse(picker.candidates(rows,set(),True))
        self.assertEqual(picker.candidates(rows,set(),False)[0][3],"win")

    def test_pages(self):
        client=Mock()
        client.read.return_value={"computer":[node(str(i),"n"+str(i)) for i in range(9)]}
        with patch.object(picker,"menu",side_effect=["N","A"]):
            self.assertEqual(picker.choose(client),"n8")

    def test_fallback(self):
        client=Mock()
        client.read.side_effect=Problem("403")
        with patch.object(picker,"menu",return_value="M"),patch.object(picker,"ask",return_value="agent"):
            self.assertEqual(picker.choose(client),"agent")

    def test_refresh(self):
        client=Mock()
        client.read.side_effect=[{"computer":[]},{"computer":[node("agent","agent")]}]
        with patch.object(picker,"menu",side_effect=["R","A"]):
            self.assertEqual(picker.choose(client),"agent")
