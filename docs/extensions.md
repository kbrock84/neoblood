# Make it yours

Press `Space` in normal mode to see the available shortcuts. Press the remaining letters without holding Space. For example, `Space c` shows code actions. Use `Space ?` to search the guide, `\` to search commands or `:extensions` to see their origins. Ctrl-N and Ctrl-P move through results. Esc cancels.

## Personal bindings

Create `~/.config/neoblood/extensions.json` with both arrays. This example changes the explorer shortcut to Space u and adds a command called Audit. Leave a binding empty to keep the command searchable without assigning a shortcut.

```json
{
  "bindings": [{"command": ":files", "keys": "u"}],
  "extensions": [{"name": "audit", "title": "Audit current buffer", "keys": "xa"}]
}
```

Map the name to a trusted executable in the existing `~/.config/neoblood/tools.json`. Merge the entry into any existing settings. Use the absolute path to [the example](../examples/guard.blood) on your system.

```json
{"extensions": {"audit": ["blood", "run", "/home/me/repos/neoblood/examples/guard.blood"]}}
```

Run `:reload`. Try `Space xa` on the demo. This example finds the unchecked subtraction. Use `:accept` or `:reject`. The editor reads up to 32 KiB of settings. Keys are one to four printable ASCII characters after Space. Duplicate commands and overlapping shortcuts such as `x` and `xa` invalidate the update. The last working bindings stay active.

## Execution contract

Startup registers commands without starting executables. The editor never loads workspace configuration as code. Invoking an external command explicitly starts one process with a temporary working directory and your user permissions. These programs can access your machine. Only install trusted tools.

Standard input is one JSON line with `command`, `revision`, UTF-8 `text`, byte offset `cursor` and `capabilities`. Return one JSON line on stdout. Echo the revision. A `message` has a `text` field. A `propose` response has `at`, `before` and `after`. The editor checks the old bytes and document revision, displays the proposal and waits for approval.

## Native commands

[defaults.blood](../src/extensions/defaults.blood) composes the built-in registry. A module registers a group, shortcut, title and Ex command. See [edit.blood](../src/extensions/edit.blood) for an example. Route commands through the workspace. Use a single revision-checked proposal for one undoable action. Binding metadata cannot execute arbitrary shell strings.

The built-in comment command toggles the current line or a visual range. Trim cleans a selection or the whole document. Comment markers cover common slash, hash and double-dash languages. Unsupported file types report a message.
