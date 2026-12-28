# Worktrees

Start Neoblood from the directory that contains your projects. Press **Space pw**, type part of a branch or folder name and press Enter. Try `Space pp` to jump back.

| Keys | Action |
| --- | --- |
| `Space pw` | Browse nested checkouts under the launch directory. |
| `Space pg` | Browse all known checkouts, including linked worktrees elsewhere. |
| `Space po` | Select an already open workspace. The previous one is highlighted. |
| `Space pp` | Toggle between the two most recent workspaces. |
| `Ctrl-G` in the browser | Switch between local and global results. |
| `Ctrl-F` in the browser | Pin or unpin the selected worktree. |
| `Ctrl-R` in the browser | Refresh discovery and Git status. |
| `Ctrl-U` in the browser | Clear the filter. |

The launch directory stays fixed when you switch. Use `:worktrees ~/other-projects` to discover another directory. The global index lives in `~/.local/share/neoblood/worktrees.db` and remembers paths and pins across restarts. It only scans directories you open and Git's linked checkouts.

**Activity** uses the latest commit time and the modification times of up to 128 changed paths. Git reports untracked directories as one entry. `+N` and `-N` show commits ahead of and behind the local upstream reference. Browsing never fetches. The first scan skips symlinked directories, dependency caches and common build outputs. Results are cached for 20 seconds. If a scan reaches 30,000 directories or 512 worktrees, use a narrower root.

## Working in several checkouts

Each open directory owns its buffers, undo history, panes, file browser and running tasks. Use `Space e` to browse its files. Workspaces stay live when you switch, up to 32 at once. Changes to shortcuts follow you. Neoblood checks directory identity before entering a checkout. Refresh if you moved or replaced a directory.

Use `:worktree add feature/buttons ui-buttons` from a checkout to create a branch at HEAD and a linked checkout under the current directory. Review the path and type `:yes` or `:no`. Choose an unused relative path with an existing parent. Use Git for removal or pruning.

Closing the last buffer with `:q` returns to the previous workspace. `:qa` and `:wqa` stop if another workspace has pending work. Save those buffers in their own workspace first. `:qa!` explicitly discards unsaved work across the editor.

[![Worktree browser and workspace switching](diagrams/worktrees.braki.svg)](diagrams/worktrees.braki)
