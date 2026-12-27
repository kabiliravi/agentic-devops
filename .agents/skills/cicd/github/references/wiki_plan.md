# github remote checks

**Nasim Kabiliravi** · Updated 2026-12-27 · [kabiliravi@gmail.com](mailto:kabiliravi@gmail.com) · [Website](https://kabiliravi.com) · [Medium](https://medium.com/@kabiliravi)

## Interactive CLI

Run `sh start.sh` or `.\start.bat` with Python 3.10+ in a trusted checkout.
Choose L for this host, S for verified SSH or X to return. Then choose W in the GitHub menu. Use A for
**Check wiki source and page inventory** and B for **Check generated indexes without writing**.
D checks prerequisites. C checks tool versions. G saves a reviewed summary
to a new file only after SAVE. P opens this guide. Z shows read-only events.
Confirm the exact target and use an authorized session. Review results
against the verification steps below before any changes.

## Verification

- `wiki_sync.py` reports `links valid`, and `wiki_index.py --check` reports the indexes are up to date.
- After merging, the `Wiki sync` run succeeds, `https://github.com/owner/repo/wiki` shows the new `Home` and sidebar, and links to pages and code open correctly.
- `git clone https://github.com/owner/repo.wiki.git` shows a commit `Sync wiki from owner/repo@<sha>` with a `Synced-From:` trailer.

## Rollback

- Revert the pull request on main; the next `Wiki sync` run republishes the previous pages.
- To restore the wiki directly, clone `owner/repo.wiki.git`, `git revert` the sync commit and push. The next sync from main overwrites it again, so fix the source too.
- Setup changes are ordinary files (`docs/wiki/`, `.wiki-sync.json`, `.github/wiki-sync/`, two workflows); revert the setup commit to remove them. Disabling Wikis hides the wiki but keeps its history.

## Safety notes

- Publishing replaces every wiki page with the source folder. `publish_wiki.sh` stops (exit 4) when the wiki was edited on the website since the last sync; copy those edits into the source before using `--force`, and only with the user's agreement.
- Publishing is visible to everyone who can see the repository (anyone, for a public repo). Get explicit confirmation before running with `--yes`, and keep secrets, internal hostnames and credentials out of pages.
- Only the publish step receives `WIKI_TOKEN`. Pull requests use read-only checks. Never paste tokens into pages, commands or logs.

[Guided operations, LangChain and LangGraph](../README.md#guided-operations-and-ai).

---

[LGPL v3 or later](../../../../../LICENSE) · [Incorporated GPL v3 terms](../../../../../COPYING)
