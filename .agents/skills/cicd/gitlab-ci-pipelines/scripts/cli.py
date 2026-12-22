# SPDX-License-Identifier: GPL-3.0-or-later
from runtime import UI
from operations import launch, require, field, location, read, document, run, output, data, count_rows

import re


def first(ui):
    text = document(ui,'Absolute .gitlab-ci.yml path')
    return ['Static review. External includes are not fetched.',
            'Workflow rules present.' if re.search(r'(?m)^workflow:',text) and 'rules:' in text else 'Review pipeline creation rules.',
            'Include declarations: '+str(len(re.findall(r'(?m)^\s*include:',text))),
            'Merge request trigger mentioned.' if 'merge_request_event' in text else 'Check merge request validation.']


def second(ui):
    text = document(ui,'Absolute .gitlab-ci.yml path')
    return ['Text markers only. Verify environment protection in GitLab.',
            *[key+' declarations: '+str(len(re.findall(r'(?m)^\s*'+key+r'\s*:',text)))
              for key in ('environment','resource_group','id_tokens','allow_failure')],
            'Manual gate mentioned.' if re.search(r'when:\s*manual',text) else 'Review deployment gates.']


if __name__ == '__main__':
    launch(__file__, {'A': ('Review pipeline triggers and templates', first), 'B': ('Check deployment safeguards', second)})
