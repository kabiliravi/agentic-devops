# SPDX-License-Identifier: GPL-3.0-only
# Copyright (C) 2026 Nasim Kabiliravi for his original contributions.
from runtime import UI
from operations import launch, require, field, location, read, document, run, output, data, count_rows

import re


def identity(ui):
    account = field(ui,'Expected AWS account (12 digits)',r'[0-9]{12}')
    region = field(ui,'AWS region',r'[a-z]{2}-[a-z0-9-]+-[0-9]+')
    actual = output('aws','sts','get-caller-identity','--region',region,'--query','Account','--output','text')
    require(actual == account, 'Account mismatch. Select the correct AWS session before continuing.')
    return region


def first(ui):
    region = identity(ui)
    configured = run('aws','configure','get','region',allowed=(0,1))[1]
    return ['AWS account matches.', 'CLI region matches.' if configured==region else
            'CLI region differs or is unset. Use the explicit region.']


def second(ui):
    region = identity(ui)
    stack = field(ui,'Stack name',r'[A-Za-z][A-Za-z0-9-]{0,127}')
    state = output('aws','cloudformation','describe-stacks','--stack-name',stack,'--region',region,
                   '--query','Stacks[0].StackStatus','--output','text')
    require(re.fullmatch('[A-Z_]+',state),'Unknown stack status.')
    return ['Account verified. Stack status: '+state]


if __name__ == '__main__':
    launch(__file__, {'A': ('Verify AWS account and region', first), 'B': ('Check CloudFormation stack status', second)})
