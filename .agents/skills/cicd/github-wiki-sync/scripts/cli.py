# SPDX-License-Identifier: GPL-3.0-or-later
from runtime import UI
from operations import launch, require, field, location, read, document, run, output, data, count_rows

from pathlib import Path
import sys
import wikilib


def inspect(ui):
    root = location(ui,'Repository directory')
    config_path = root/'.wiki-sync.json'
    require(not config_path.is_symlink(),'Linked configuration rejected.')
    try:
        config = wikilib.load_config(root)
        source = root/config['source']
        require(source.resolve()==source and source.is_relative_to(root) and source!=root,
                'Choose a wiki source folder within the repository.')
        pages, assets = wikilib.collect(root,config)
    except wikilib.WikiError:
        require(False,'Review wiki source configuration, invalid names or duplicate pages.')
    return root,pages,assets


def first(ui):
    _,pages,assets = inspect(ui)
    return [f'Wiki pages: {len(pages)}. Assets: {len(assets)}.',
            'Home page detected.' if 'Home' in pages.values() else 'Home page missing.']


def second(ui):
    root,_,_ = inspect(ui)
    status,summary = run(sys.executable,'-B',str(Path(__file__).with_name('wiki_index.py')),
                         '--repo-dir',str(root),'--check',allowed=(0,1))
    require(not status or 'Out of date:' in summary, 'Index check failed. Inspect configuration.')
    return ['Indexes need regeneration.' if status else 'No stale index blocks reported.',
            'Check index markers.' if 'no wiki-index markers' in summary else 'No files modified.']


if __name__ == '__main__':
    launch(__file__, {'A': ('Check wiki source and page inventory', first), 'B': ('Check generated indexes without writing', second)})
