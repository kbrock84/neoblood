# Deliver one milestone ticket

[Open the Braki graph](../workflows/deliver.braki) · [Product roadmap](roadmap.md) · [GitHub issues](https://github.com/kbrock84/neoblood/issues)

Run from the root of a clean, committed Linux checkout. Use Braki 0.1.0-beta.1, Git, Python 3.10+, authenticated `gh`, the [editor build and test tools](../README.md#development), and a signed-in agent CLI. The commands below use the WSL installations of `braki` and Codex (`--agent gpt`). This is the development workflow. The editor’s OpenCode and ACP support is a separate roadmap item.

## Try it offline

```sh
cd ~/repos/neoblood
make delivery-plan
make delivery-test
```

The tests use real Braki and temporary Git worktrees with stand-ins for GitHub and Codex. A barrier forces all four reviewers to be alive at once. The tests also check early exits, failed checks, changed milestones, the three-round ceiling and publishing to a disposable local remote. No provider credentials are needed.

## Put a ticket in the queue

Use the GitHub UI to assign an existing issue to the active milestone, or run the following **once** to create a public issue in `kbrock84/neoblood`. This command reuses an exact milestone title, creates it if missing and refuses a closed match. The printed number after `milestone` is the GitHub milestone number. It can differ from the roadmap heading number.

```sh
python3 tools/delivery.py add --milestone '1. Reliable editor' \
  --title 'Welcome users with a Blood-themed startup screen' \
  --body examples/welcome-ticket.md
```

## Run Braki

```sh
braki run workflows/deliver.braki --agent gpt --tui
```

Enter the **GitHub milestone number** and an issue number or `next`. To set these up front, append e.g. `--set milestone=7 --set ticket=42`. The live run invokes billable agents. Keep Braki’s default worktree isolation and inspect command approvals. In particular, `check` runs the candidate’s `make ci` as your user. Only run trusted tickets in a trusted checkout. A worktree protects the original files but shares the machine and Git repository.

1. **Select.** `next` takes the oldest unassigned open issue in the chosen open milestone. An explicit issue may be assigned but must belong to that milestone. Both paths skip PRs and tickets reserved by a draft from this workflow. There is no cross-milestone fallback. Start one run per ticket. Selection does not claim an issue on GitHub, so choose explicit, distinct numbers for concurrent runs.
2. **Refine.** The planner reads the roadmap, sources and tests. It defines acceptance criteria, exclusions and the smallest reversible plan. Ambiguous, oversized or misplaced work goes to the maintainer. The ticket is rechecked before the first edit.
3. **Implement and verify.** One writable agent changes the worktree. Braki runs whitespace checks and `make ci`. New files enter the diff through Git’s intent-to-add flag. No commit happens here.
4. **Review in parallel.** Four read-only agents inspect the complete change for adversarial cases, performance, architecture and minimality, and UX. Each provides a verdict and evidence. A failed check, empty diff, missing evidence or non-passing verdict prevents approval.
5. **Request feedback again.** The editor agent addresses findings and documents disagreements. All four reviewers see the revised candidate and previous feedback. Three explicit rounds preserve parallelism in Braki beta.1. After round three, unresolved work goes to you with `HOLD`. There is no unreviewed fourth edit.
6. **Handoff.** `READY` means all checks and reviews passed. You still decide whether to publish. A changed issue, base commit or diff triggers `HOLD`. A command or agent crash stops Braki. Inspect its run log and retained worktree before retrying.

## Inspect and optionally queue a draft PR

In the **worktree printed by Braki**, inspect the report and diff. The report stays in local Git metadata. If there were no edits, Braki can remove its clean copy and retain the result under `~/.braki/runs`.

```sh
cat "$(git rev-parse --absolute-git-dir)/neoblood-review.md"
git diff HEAD
```

After reviewing a `READY` result, commit the exact candidate as one commit. Describe the behavior, verification and any justified size exception in the commit message. The following `draft` command **pushes the branch and opens a public draft PR**. It publishes the commit message, issue reference and test summary. Review logs stay local.

```sh
git commit -a
python3 tools/delivery.py draft --base main
```

The base must already exist on GitHub at the reviewed starting commit. An empty remote needs its initial branch published separately. The helper checks the candidate against the reviewed diff, the milestone, issue freshness and the remote base. It never force-pushes, merges or closes a ticket. Close the issue when the change lands.

For a stack, publish the parent draft first. From its clean worktree, run the same graph for a different ticket in the same milestone. In the new child worktree, inspect and commit as above. Use `--base braki/PARENT_BRANCH_NAME` with the actual parent branch. The child PR then shows only the incremental change. Retarget or rebase it when the parent lands and repeat review if its content changes.
