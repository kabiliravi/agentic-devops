# GitHub wiki rules

**Nasim Kabiliravi** · Updated 2026-12-27 · [kabiliravi@gmail.com](mailto:kabiliravi@gmail.com) · [Website](https://kabiliravi.com) · [Medium](https://medium.com/@kabiliravi)

SPDX-License-Identifier: LGPL-3.0-or-later

How GitHub wikis behave, and how the source folder maps to them. Used by [SKILL.md](../SKILL.md).

## URLs

| URL | What it is |
| --- | --- |
| `https://github.com/OWNER/REPO` | The repository's Code tab |
| `https://github.com/OWNER/REPO/wiki` | The wiki on the website |
| `https://github.com/OWNER/REPO/wiki/Page-Name` | One wiki page |
| `https://github.com/OWNER/REPO.git` | Git URL of the repository |
| `https://github.com/OWNER/REPO.wiki.git` | Git URL of the wiki (a separate repository) |
| `https://github.com/OWNER/REPO.wiki` | Not a page (404); never link to it |

## How a wiki works

- A wiki is a separate git repository, `REPO.wiki.git`, with its own history. Pull requests and branch protection do not apply to it.
- It exists only after the first page is saved on the website. Before that, cloning or pushing fails with "Repository not found". There is no API to create it.
- Anyone with write access to the repository can edit the wiki on the website (and for public repos, optionally anyone signed in, per the repository setting).
- Pages are Markdown files. The file name is the page name: `Binary-Search.md` is the page "Binary Search" at `/wiki/Binary-Search`.
- `Home.md` is the start page. `_Sidebar.md` and `_Footer.md` are shown on every page.
- The website addresses pages by name only, so names must be unique even if files sit in folders.

## Source folder rules (docs/wiki)

The sync keeps the wiki in the main repository so it is reviewed in pull requests and versioned with the code.

| In `docs/wiki` (Code tab) | Published wiki |
| --- | --- |
| `algorithms/sorting/Quick-Sort.md` | page `Quick-Sort` (folders flattened) |
| `[Quick Sort](algorithms/sorting/Quick-Sort.md)` | `[Quick Sort](Quick-Sort)` |
| `[Home](../../Home.md#pages)` | `[Home](Home#pages)` |
| `[code](../../../../algorithms/sorting/quick-sort/go)` | `https://github.com/OWNER/REPO/tree/main/algorithms/sorting/quick-sort/go` |
| `![diagram](../../images/flow.png)` | `![diagram](images/flow.png)` |
| `README.md`, `templates/**`, dot-files | not published |

- Use hyphens in file names; spaces and `\ / : * ? " < > | # %` are rejected.
- Keep `Home.md`, `_Sidebar.md` and `_Footer.md` at the top of the source folder.
- Links inside code blocks and code spans are left alone. `[[Page Name]]` links are checked but not rewritten (they only render on the wiki).
- Broken links to pages, images or code fail the check, so fix them before merging.

## Page index markers

`wiki_index.py` rewrites only the text between these markers in `Home.md` and `_Sidebar.md`, grouping pages by folder:

```markdown
<!-- wiki-index:start -->
<!-- wiki-index:end -->
```

## .wiki-sync.json

```json
{
  "source": "docs/wiki",
  "branch": "main",
  "exclude": ["README.md", "**/README.md", "templates/**"],
  "map": [
    {"code": "algorithms/{category}/{topic}/**", "page": "algorithms/{category}/{Topic}.md"}
  ],
  "reviewed_through": null
}
```

- `map` connects code paths to pages for `wiki_changes.py`. `{name}` captures one path segment, `**` matches anything, `*` matches within a segment. In `page`, `{topic}` inserts the captured text and `{Topic}` inserts it title-cased with hyphens (`binary_search` becomes `Binary-Search`). The first matching rule wins.
- `reviewed_through` is the last main commit whose changes the wiki describes. `wiki_changes.py --mark-reviewed` updates it; `null` means every tracked file is considered.

## Publishing credentials

Set the repository Actions secret `WIKI_TOKEN` to a classic personal access token from an account with wiki write access. Use `public_repo` for public repositories or `repo` for private repositories.

In **Settings → Secrets and variables → Actions → New repository secret**, enter
`WIKI_TOKEN`. Use a short expiration and limit the account's repository access.
Authorize the token for organization SSO if required. If classic tokens are
blocked, consult the organization administrator before enabling publication.
This workflow rejects fine-grained PATs and has no built-in token fallback.
To disable publishing, remove the secret and revoke the dedicated token.

## Workflows installed by init_wiki.py

- `.github/workflows/wiki-sync.yml` checks pages, links and indexes on pull requests without the publishing secret. Pushes and manual runs on the configured branch publish using `WIKI_TOKEN`. A missing token or clone failure fails the job. An empty wiki triggers a first-page warning.
- `.github/workflows/wiki-drift.yml`: after code merges to main, lists pages that may need an update in the job summary. It changes nothing.

## Troubleshooting

| Symptom | Cause | Fix |
| --- | --- | --- |
| `Repository not found` when cloning `REPO.wiki.git` | Wiki not initialized, or Wikis disabled | Enable Wikis, create the first page on the website |
| Workflow warning "Wiki not initialized" | Same | Create the first page, then re-run the workflow |
| `publish_wiki.sh` exit 4 | Pages were edited on the website | Copy the edits into `docs/wiki`, or `--force` with agreement |
| Page link shows "Create new page" | Link to a page name that does not exist | Run `wiki_sync.py`; it reports broken links |
| Wiki shows a page named `README` or a template | Old setup published them | They are excluded now; the next sync removes them |
| `commit ... is not in this clone` | Shallow clone | `git fetch --unshallow` |
| Push rejected with 403 in Actions | Token cannot write to the wiki | Check `WIKI_TOKEN` expiry, scopes, account access and SSO authorization |

[Guided operations, LangChain and LangGraph](../README.md#guided-operations-and-ai).

---

[LGPL v3 or later](../../../../../LICENSE) · [Incorporated GPL v3 terms](../../../../../COPYING)
