# Make it yours

Press `Space` in normal mode to see the available shortcuts. Press the remaining letters without holding Space. For example, `Space c` shows code actions. Use `Space ?` to search the guide, `\` to search commands or `:extensions` to see their origins. Ctrl-N and Ctrl-P move through results. Esc cancels.

## Install from the library

Open `Space x i` or `:library`. Type to filter and move with the arrows or Ctrl-N / Ctrl-P. Press **Tab** or **Space** to mark a package. Press it again on a marked row to unmark it. Ctrl-U clears the filter and keeps your marks. **Enter** reviews the whole selection. Press **y** to install or **n** to decline. With no marks, Enter opens the usual actions for the current package.

You can also run `:install go yaml typescript`. Review the versions and sources in the task dock and confirm with `:yes`. Use `:permission` to read a long request. The Blood worker skips current packages, combines aliases such as `css` and `json`, and installs up to three at once. Each package becomes available as soon as its files pass validation. `:tasks` hides or shows the dock while you edit. `:cancel` stops unfinished work. A failed package keeps its previous version and leaves other successes in place. A different Go release always needs a separate approval. Package managers never receive buffer text.

| Command | Adds | Needs |
| --- | --- | --- |
| `:install go` | Go via gopls | Compatible Go on PATH or in `/usr/local/go/bin` |
| `:install typescript` | TypeScript, TSX, JavaScript, JSX | Node.js 22+ and npm |
| `:install yaml` | YAML, YML | Node.js 22+ and npm |
| `:install css` or `:install json` | CSS, SCSS, Less, HTML, JSON, JSONC | Node.js 22+ and npm |
| `:install vue` | Vue components with a matching TypeScript plugin | Node.js 22+ and npm |
| `:install svelte` | Svelte components | Node.js 22+ and npm |
| `:install ruby` | [Ruby LSP](https://shopify.github.io/ruby-lsp/) for Ruby, Gemfile and Rakefile | Ruby 3+, RubyGems, Bundler and native build tools |
| `:install elixir` | [Expert](https://github.com/expert-lsp/expert) for Elixir and HEEx | curl and the project's Elixir toolchain |
| `:install kotlin` | [JetBrains Kotlin LSP](https://github.com/Kotlin/kotlin-lsp/releases) for Kotlin and Kotlin scripts | curl and tar on Linux or ditto on macOS. Includes the JetBrains runtime |
| `:install python` or `:install bash` | Pyright or Bash language server | Node.js 22+ and npm |
| `:install stats` | Word and byte counts | Bundled Blood |
| `:install dedupe` | Propose removing the first adjacent duplicate line | Bundled Blood |

For Go, the installer honors `commands.go` in `~/.config/neoblood/tools.json`. By default it looks for `go` on PATH first, then in `/usr/local/go/bin`. The default gopls server gets the same fallback when loading a workspace, including in WSL. Your shell PATH stays unchanged. If `commands.go` points to a custom SDK elsewhere, put its `bin` directory on PATH for gopls or set `servers.go` to a wrapper that supplies it.

Neoblood downloads the pinned `golang.org/x/tools/gopls` module before installation. This lets Go check its configured sources for the separate language server even when the first source only has the parent `x/tools` module. If the pin is missing, Neoblood can offer another stable release from the same configuration. Confirm the displayed version with `:yes` or keep your current setup with `:no`. The installer verifies the exact version before activating it and never downgrades an installed server.

If the source has no gopls releases, check `go env GOPROXY` or put an approved `gopls` on PATH. Try `:symbols` in a Go file to check it.

The CSS, SCSS, Less, HTML, JSON and JSONC names all manage the same package. Installing one makes all six available. Removing any one deactivates the shared package. The confirmation lists the affected languages.

Kotlin and Elixir downloads are pinned by platform and verified with SHA-256 on Linux and macOS (x86-64 and arm64). A failed download leaves the previous version active. Ruby LSP may use Bundler and create a `.ruby-lsp` folder in your project on first launch. The Vue pack starts its own TypeScript helper for the current request. No separate TypeScript install is required.

Language servers start on request. In a trusted project press `Space c s` for symbols, `Space c d` for diagnostics, `K` for hover and `gd` for definition. Server capabilities vary. Use `:extension stats` for a message or `:extension dedupe` for a diff. Approve edits with `:accept` or decline with `:reject`. New commands appear in `:extensions` immediately.

`:update go` checks the Go package. `:update extensions` updates or repairs every installed library package against the bundled [catalog](../extensions/catalog.json). `:uninstall go` deactivates its copy. Version directories stay cached under `~/.local/share/neoblood/extensions` so existing processes can finish. Personal `tools.json` entries take priority over managed packages. The optional `make demo-languages` tools are a separate fallback.

Browsing, installing, removing and running library commands use a native Blood worker in the editor binary. Keep `extensions/` and `.blood/bin/blood` beside it. The same Blood worker connects to language servers on request. The Blood worker also coordinates editor updates. The full build still needs its normal build tools. Downloads run with your user permissions. The catalog pins direct package versions and disables npm install scripts. It never reads a package list from the project you open.

[![Extension library installation flow](diagrams/library.braki.svg)](diagrams/library.braki)

## Update Neoblood

Press `Space x u` or type `:update` to choose what to update. Each action asks for approval in the task dock. Type `:yes` or `:no` and press Enter. Use `:tasks` to hide or show progress and `:cancel` to stop the selected job.

| Command | What changes |
| --- | --- |
| `:update all` | Build the editor, then update every managed package using the new catalog. |
| `:update editor` | Build Neoblood, Braki and Drip from the official [main branch](https://github.com/kbrock84/neoblood/tree/main). |
| `:update extensions` | Check installed library packages against the catalog bundled with the running editor. |

Editor updates require the [full build prerequisites](../README.md#install) and network access. The updater builds at `~/.local/share/neoblood/editors/` and checks the launcher and tools before switching `~/.local/bin/neoblood`. It can create the link, switch it from this checkout or replace a link to a managed version. It leaves unrelated launchers alone. A failed build leaves the old launcher in place.

Keep editing while it builds. Save normally and reopen with `~/.local/bin/neoblood` to use the new version. Running `./neoblood` still uses your source checkout. Previous builds remain under the editors directory. Managed packages switch individually on success, so cancelling or failing later steps keeps completed updates. The updater leaves custom commands in `tools.json`, manually installed tools and their update policies to you.

[![Editor and extension update flow](diagrams/updates.braki.svg)](diagrams/updates.braki)

## Write a Blood extension

Copy [stats.blood](../extensions/stats.blood) for a read-only command or [dedupe.blood](../extensions/dedupe.blood) for an edit. Give it a new name and change the response. Register its absolute path using the two files below. The local example does not need a catalog entry. To contribute to the bundled library, add a file in `extensions/` and an entry in `catalog.json` with `source` set to `blood`. Raise its three-part version for every change, including dependency changes.

## Try a binding in the current session

Use `:extensions` to find a command. Type `:bind rr :wincmd l` and press Enter to move the right-pane action from `Space w l` to `Space r r`. The Space menu and searchable guide update immediately. Use `:unbind rr` to leave that action available through the command palette only. A successful `:reload` restores saved settings and defaults across all buffers.

Use the exact registered command, including any arguments. For example, `:bind qa :chat opencode` moves OpenCode chat and `:bind xy :extension audit` moves an installed extension. An unknown command or conflicting prefix leaves the current shortcuts intact. This applies to Space shortcuts. `:map H 0` is a separate, single normal-mode mapping for the current buffer.

## Personal bindings

Create `~/.config/neoblood/extensions.json` with both arrays. This example changes the explorer shortcut to Space u, moves focus right with Space rr and adds a command called Audit. Leave a binding empty to keep the command searchable without assigning a shortcut.

```json
{
  "bindings": [
    {"command": ":files", "keys": "u"},
    {"command": ":wincmd l", "keys": "rr"}
  ],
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

## Worktree tools and session profiles

Run `:inspect-tools` to find the physical workspace directory, active profile,
programs and settings sources. Filter by tool name or source, move with Ctrl-N/P,
and press Esc to close. The inspector looks up executables without running them.
It omits arguments and lists configured servers and extensions, the current
buffer's default server when available, and agent and command choices. A
custom `commands.finder` handles file search ahead of `commands.search`.

Put this in **your** `~/.config/neoblood/tools.json`. Use the exact absolute
workspace directory shown in the inspector. Project files cannot supply tools.

```json
{
  "commands": { "search": ["rg"] },
  "worktrees": {
    "/Users/me/src/app": {
      "servers": { "go": ["/opt/homebrew/bin/gopls"] },
      "commands": { "search": ["/Users/me/bin/bgrep"] }
    }
  },
  "profiles": {
    "local": {
      "agents": { "codex": false },
      "commands": { "search": ["rg", "--threads", "2"] }
    }
  }
}
```

Use `:profile local` for the current workspace session. `:profile -` clears
that selection. Switching away and back retains it until the workspace closes.
Each new job keeps the profile selected when it was queued. It resolves
entries in `commands`, `agents`, `servers` and `extensions`
from the selected profile, then the worktree, then user settings, then defaults.
An entry replaces the whole argument list. Running jobs and connected chats
keep their original programs. Changes on disk apply on the next job. If the
active profile is deleted, reset it with `:profile -`.

## Replace a built-in action

Use `:capabilities` to choose an action and a registered extension. You can also
run `:provide hover audit` and try `K`, `Space ch` or `:hover`. They use the same
provider. The welcome screen's `f` uses the `files` provider. Use
`:provide hover builtin` to restore the native action. The provider ID `builtin`
is reserved. An extension with that name still runs via `:extension builtin`. Session
choices follow your shortcuts across workspaces. `:reload` restores saved choices.

To persist this, add `"providers": {"hover": "audit"}` alongside `extensions`
in `extensions.json`. The name must match an extension registered in the palette.
The executable is resolved using the active workspace's tool profile. A missing
provider or invalid setting never silently runs a different extension.

Providers receive the normal snapshot with a `context` object. `capability` is
the action name without a colon and `argument` is the rest of the command,
such as `split` for `:diff split`. `path` identifies the current buffer.
`selection` and `linewise` describe Visual mode. `start` and `end` are the
inclusive start and exclusive end byte offsets, both at the cursor without
a selection. Visual commands such as `Vj:comment` and `vll:extension audit`
pass the same selected bytes as a shortcut. Every provider receives the current
buffer, including a replacement file picker. Register only tools you trust with
this content.

The published actions are `find`, `grep`, `files`, `buffers`, `hover`,
`definition`, `lsp`, `symbols`, `folds`, `comment`, `trim`, `git`, `diff` and
`preview`. Saving, quitting and granting permissions remain editor operations.

## Build extension UI

Try the [Blood outline example](../examples/outline.blood) with a Markdown or
Blood file. Merge the following into `~/.config/neoblood/extensions.json`.

```json
{
  "extensions": [
    {"name":"outline","title":"Outline","keys":""},
    {"name":"outline-pane","title":"Outline pane","keys":""},
    {"name":"outline-view","title":"Outline view","keys":""},
    {"name":"outline-header","title":"Outline header","keys":""},
    {"name":"outline-status","title":"Outline status","keys":""}
  ],
  "providers":{"symbols":"outline"}
}
```

In `~/.config/neoblood/tools.json`, replace `/absolute/path` with the path
to your checkout. Each name invokes the same program.

```json
{
  "extensions": {
    "outline":["blood","run","/absolute/path/examples/outline.blood"],
    "outline-pane":["blood","run","/absolute/path/examples/outline.blood"],
    "outline-view":["blood","run","/absolute/path/examples/outline.blood"],
    "outline-header":["blood","run","/absolute/path/examples/outline.blood"],
    "outline-status":["blood","run","/absolute/path/examples/outline.blood"]
  }
}
```

Run `:reload`. Use `Space cs` for a searchable outline or
`:extension outline-pane` for a side pane. Press `j`/`k`, `g`/`G`,
`z` to zoom, `/` to filter, Enter to jump, or `q` to close.
A narrow terminal uses the full width. Run `:extension outline-status`
to show the number of headings in place of the normal hint row.

### Return a view from your own tool

Echo the snapshot revision. Use a `picker` for type-to-filter results, `pane`
for a side overlay or `view` for a full-screen list. The editor owns drawing,
focus and keyboard handling. Results cannot execute arbitrary Ex commands.

```json
{"revision":1,"kind":"pane","title":"Changes","rows":[
  {"key":"1","title":"Parser","detail":"Current document","line":8},
  {"key":"2","title":"Guide","path":"docs/extensions.md","line":3},
  {"key":"3","title":"Count headings","extension":"outline-status"}
]}
```

A row can jump to a one-based line in this buffer, open a regular relative
file with an optional line, switch to a `buffer` ID, or invoke a registered
`extension`. A row with no action displays its detail. The snapshot's
`context.workspace` identifies the active workspace. A `buffers` replacement
receives `context.buffers` with `id`, `title`, `modified` and `active` fields.
Use `context.path` for the buffer name. The program runs in a temporary directory.

Return a `component` with `slot` set to `header` or `status` and a plain `text`
field to fill the right side of the single-buffer header or the bottom hint row.
The editor keeps the command prompt and native mode indicators. Components
survive cursor movement and disappear on edit. `:surface clear` clears both
slots and cancels pending presentation.

```json
{"revision":1,"kind":"component","slot":"status","text":"4 headings"}
```

Use `:surface` to reopen the latest result for the current document revision.
A late response will not replace a newer menu or interrupt typing. Views
support up to 512 rows and a 128 KiB response. Keep each label on one line.

[![Extension views and buffer components](diagrams/capabilities.braki.svg)](diagrams/capabilities.braki)
