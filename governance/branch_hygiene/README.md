# Branch hygiene

Lossless burn-down of stale branches, census of 2026-10-11 against `main`.
244 non-default branches were classified; 1 with an open pull request
are kept and not listed.

| List | Mode | Branches |
| --- | --- | --- |
| `W1_DELETE_MERGED_20261011.tsv` | delete | 58 |
| `W2_ARCHIVE_SUPERSEDED_20261011.tsv` | archive | 152 |
| `W3_ARCHIVE_EVOLVED_20261011.tsv` | archive | 18 |
| `W4_ARCHIVE_NEVER_LANDED_20261011.tsv` | archive | 15 |

Run a list with **Actions → Branch hygiene (lossless) → Run workflow**: first with
`execute` off (dry run), then on. `scripts/branch_hygiene_delete.py` re-checks every
branch at run time and skips it unless its head is still the census SHA, it is not
protected and has no open pull request, and:

- `delete`: every commit is on `main`, or a merged pull request has this exact head
  (the commits stay reachable as `refs/pull/<n>/head`);
- `archive`: the head is first tagged `archive/<branch>` and the tag is read back.

Restore any branch with the command in the run's receipt:
`git push origin <sha>:refs/heads/<branch>` (for archived ones the tag also works:
`git push origin archive/<branch>:refs/heads/<branch>`).

Run `W4_ARCHIVE_NEVER_LANDED` only after its branches are reviewed for
unlanded fixes.

## W5 regrowth census, 2026-10-24

Branches grew back from 17 to 41 after the 2026-10-11 burn-down. Each new
branch was classified the same way, and every unmerged one was read against
`main` (3-way `git merge-tree`). The decisions and evidence per branch are in
the census ledger in the owner's project folder.

| List | Mode | Branches |
| --- | --- | --- |
| `W1_DELETE_MERGED_20261024.tsv` | delete | 6 |
| `W2_ARCHIVE_SUPERSEDED_20261024.tsv` | archive | 5 |
| `W3_ARCHIVE_EVOLVED_20261024.tsv` | archive | 3 |

Not listed on purpose:

- 4 branches whose work is re-landed by its own PR (certifi floor, Docker
  healthcheck, LF receipt writers, Mycelium observation binder). Archive them
  once those PRs merge.
- 2 branches held for the owner: `repair/20261013-postmerge-ruff-i001` adds
  an 80% changed-line admission gate, and
  `work/disjoint-census-verification-20261013` was staged with "no new PR".
- `automation/update-docs` (live automation) and 5 dependabot branches with
  open PRs.
- The 15 branches of `W4_ARCHIVE_NEVER_LANDED_20261011.tsv`: their heads are
  unchanged, and the 2026-10-12 consolidation decided every one of them, so
  that list is ready to run as it is.

Five of the W2 branches carry only a receipt commit that
`missioncontrol-inventory-autoregen.yml` pushed seconds after the PR merged;
a separate PR makes the autoregen workflow skip PRs that are no longer open.

## W8 census, 2026-10-25

All 38 branches were checked again against `main` (563a1212). No branch is
new since the W5 census apart from `automation/metrics`, and no head on a
ready list or a held branch has moved. There are no open pull requests.

| List | Mode | Branches |
| --- | --- | --- |
| `W8_ARCHIVE_SUPERSEDED_20261025.tsv` | archive | 4 |

The list holds the source branches of the W6 re-land PRs, which all merged
on 2026-10-25: #1175 (certifi floor), #1176 (Docker healthcheck), #1177 (LF
receipt writers) and #1178 (Mycelium observation binder). Their fixes are on
`main`. A 3-way merge with `main` adds only regenerable receipts or a
reworded comment.

Not listed on purpose:

- `automation/metrics` and `automation/update-docs`: live automation branches
  that their workflows force-push.
- `repair/20261013-postmerge-ruff-i001` and
  `work/disjoint-census-verification-20261013`: still held for the owner,
  heads unchanged.
- The 29 branches already on the `*_20261024.tsv` lists and
  `W4_ARCHIVE_NEVER_LANDED_20261011.tsv`: their heads are unchanged, so those
  lists are ready to run as they are.

## W9 held-branch close-out, 2026-10-25

The two branches held for the owner since W5 are closed out using the W8
held-branch review (decision letters as in that review). Both heads are
unchanged (checked live on 2026-10-25) and neither has a pull request.

| List | Mode | Branches |
| --- | --- | --- |
| `W9_ARCHIVE_HELD_20261025.tsv` | archive | 2 |

- `repair/20261013-postmerge-ruff-i001` (`77e7cba6`), decision **B**: its
  changed-line coverage script, its 9 + 5 tests and the I001 fix are re-landed
  by the PR from `claude/w9-changed-line-coverage-report-only`, with the 80%
  gate report-only (owner policy, repo variable
  `CHANGED_LINE_COVERAGE_TARGET`). **Run this row only after that PR has
  merged.** The frozen CI observation JSON and the branch-only push trigger
  are not re-landed; the archive tag keeps them.
- `work/disjoint-census-verification-20261013` (`ad19091f`), decision **C**:
  staged by the owner with "no main push or new PR". The census validator,
  collector and advisory dashboard stay on the archive tag for #989 and #977;
  revisit when #989 produces the census JSON.

A dry run on 2026-10-25 reported both rows lossless (`archived_as_tag`).

## W12 archive list, 2026-11-16

`W12_ARCHIVE_SUPERSEDED_20261116.tsv` (archive, 2 branches), checked against
`main` 72babf87.

- `test/coverage-waves-l3-20261026` and `test/coverage-waves-l3-20261026-next1`
  are the heads of #1214 and #1215. The owner closed both unmerged as
  superseded by #1216, which merged on 2026-11-03 and put
  `tests/coverage_waves/` (waves 1 to 16) on `main`. Only the older wave
  1 to 4 test bodies and their autoregen receipts differ, and the archive tags
  keep them.

A dry run on 2026-11-16 reported both rows lossless (`archived_as_tag`).
Each tag can be restored with
`git push origin archive/<branch>:refs/heads/<branch>`.

## W14 census and one-dispatch queue, 2026-11-23

No list has run since 2026-10-25. A dry run against live heads on 2026-11-23
found every pending list still lossless (31/31 rows, W4 included). Of the 42
branches, 31 are on those lists, 2 are rolling bot branches, 2 have open PRs, 2
are active work from 11-16 and 11-23 with no PR yet, and 4 are new:

`W14_DELETE_MERGED_20261123.tsv` (delete, 4 branches): the `hold/*` copies
of `fix/` branches whose exact head commits merged in #1310, #1312 (two) and
#1316. Every commit is on `main`.

`READY_20261123.queue` names the 6 ready lists in order. Dispatch the workflow
with `list` set to the queue file, first as a dry run, then with `execute` on.
The script runs the lists as one job with every guard per row, the receipt
names the list each row came from, and the job summary gives counts per list.
A queue entry must be a `.tsv` file name in this folder, and a branch may
appear only once across the queue. `W4_ARCHIVE_NEVER_LANDED_20261011.tsv` was added
to the queue on 2026-11-28, on the owner's decision. A dry run of the queue: 20/20 lossless.
