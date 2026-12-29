# Worktrees

Start Neoblood from the directory that contains your projects. Press **Space pw**, type part of a branch or folder name and press Enter. Try `Space pp` to jump back.

| Keys | Action |
| --- | --- |
| `Space pw` | Browse nested checkouts under the launch directory. |
| `Space pg` | Browse all known checkouts, including linked worktrees elsewhere. |
| `Space px` or `:worktree remove` | Browse known checkouts with Enter set to review removal. |
| `x` in the browser | Review removal of the selected checkout. Type `xx` or uppercase `X` to filter for x. |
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

Use `:worktree add feature/buttons ui-buttons` from a checkout to create a branch at HEAD and a linked checkout under the current directory. Review the path and type `:yes` or `:no`. Choose an unused relative path with an existing parent. Use Git for pruning stale entries.

## Removing old worktrees

In either worktree list, press **x** on a linked checkout. Check the full path and branch, then press **Ctrl-Y** to remove the checkout or **Esc** to cancel. The branch stays in Git. The filter stays in place and the next row is selected, so you can repeat `x` and `Ctrl-Y` without reopening the browser. **Space px** opens the global list with Enter also set to review removal.

Neoblood checks the selection again at confirmation. Close open workspaces and buffers in the checkout first. It checks all buffers in this editor and the workspace history lock held by other Neoblood windows. Windows with `NEOBLOOD_HISTORY=0` or an unavailable lock and other applications can still have the folder open. Main checkouts, locked or replaced worktrees, nested repositories, local changes, untracked and ignored files, and index flags that hide changes block removal. Check `git status --ignored` before deciding what to keep. Give a detached commit a branch or tag if no ref keeps it reachable. The browser uses `git worktree remove` without force. Press **Ctrl-R** to refresh after resolving a refusal.

Closing the last buffer with `:q` returns to the previous workspace. `:qa` checks for pending work everywhere. `:wqa` saves modified files in each open workspace, resolving relative names in their own directories. An external file change, running terminal, unsent chat draft or pending task in another workspace keeps the editor open. Use `Space po` to inspect that workspace. Earlier successful writes stay on disk. `:qa!` explicitly discards unsaved work across the editor.

[![Worktree browser and workspace switching](diagrams/worktrees.braki.svg)](diagrams/worktrees.braki)

## Agent sessions

`Space aj` switches chats in the active workspace. **Space ag** lists chats in all open workspaces. Selecting a chat follows it to its checkout without restarting the provider. In the composer, press Esc before using a Space shortcut.

Use **Space aw** with an idle chat. Clear attachments and resolve pending edits first. Check the provider and full destination path. Cancel is selected by default.

- **Move** transfers the local chat and draft. The provider starts in a temporary directory on the next send.
- **Assign** starts the provider inside the selected checkout on the next send. Its tools can read and edit files directly. Use trusted providers. Both modes run with your system privileges.

Switching the checkout for a chat closes its old connection. Earlier messages stay in the local transcript and are never replayed to a different checkout. Neoblood keeps idle chats connected. If the provider disconnects, use `Space aj` to reopen the chat. The next send tries [ACP session loading](https://agentclientprotocol.com/protocol/session-setup) when available. If loading fails, the draft stays local for you to retry. Moving to another checkout starts a fresh provider session.

Use **Space ah** to find [saved conversations](../README.md#find-an-earlier-conversation) across closed workspaces and ordinary folders. Press `Ctrl-G` for the current folder only.

When you close a workspace, including a folder outside Git, Neoblood stores recent chat history and resumable session IDs in private, unencrypted files under `~/.local/share/neoblood/sessions/`. This includes prompts, replies and tool output. The editor keeps up to 24 chats per workspace, with up to 192 recent lines per chat. It skips cancelled chats and one-turn `@buffer` reviews. It never restores pending commands, unsent drafts, attachments, approvals or edits. Project access must be confirmed again after restart. Only one editor can own a workspace archive at a time. Set `NEOBLOOD_HISTORY=0` before starting to disable archive reads and writes.

An ACP client can [extend the protocol](https://agentclientprotocol.com/protocol/v1/extensibility) with a worktree suggestion. Neoblood advertises `clientCapabilities._meta["neoblood.dev/worktree"]` during interactive chat. A provider can send the following request with its current session ID and a known absolute path.

```json
{"jsonrpc":"2.0","id":37,"method":"_neoblood/worktree","params":{"sessionId":"current-id","path":"/home/me/repos/ui-buttons"}}
```

`{"requested":true}` means the request prefilled the target picker. The user still selects the destination and access level with `Space aw`. Providers without this extension can use the same user-driven picker.

[![Agent assignment and local history](diagrams/worktree-agents.braki.svg)](diagrams/worktree-agents.braki)
