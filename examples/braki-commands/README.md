# Add a Braki command

Register a saved workflow once, then call it from the command palette, a Space shortcut or the command line. Workflows can use any executable. The [Blood step SDK](https://github.com/kbrock84/braki/blob/main/docs/step-sdk.md) handles typed inputs and results for Blood commands.

[View the command flow](../../docs/diagrams/commands.braki.svg)

## Try the Git summary

From the Neoblood repository root on Blood 0.0.30, build the editor and the example separately.

```sh
make
export PATH="$PWD/.blood/bin:$PATH"
(cd examples/braki-commands && blood pkg fetch && blood --frozen build -o ../../.blood/bin/change-summary)
./neoblood README.md
```

Add the following `workflows` array to `~/.config/neoblood/extensions.json`, preserving your other settings.

```json
{
  "workflows": [
    {
      "name": "summary",
      "title": "Summarize Git changes",
      "keys": "wg",
      "path": "examples/braki-commands/summary.braki"
    }
  ]
}
```

Use `:reload`, then `:braki summary`, `Space wg` or `:commands` and search for the title. Inspect the plan and press `y` then Enter to approve. Git reports changed paths. The Blood step counts tracked changes and untracked entries. Braki shows the counts for review. Choose `1` then Enter to continue. At DONE, press `q` to return to the same editor session.

## Bring your own workflow

- Choose a unique command name with letters, digits, dashes or underscores. Omit `keys` to keep it searchable without a shortcut. Use `bindings` to remap the full command. Invalid settings or key collisions leave your previous configuration active.
- Paths start at the current workspace root. Use a saved `.braki` file without symlinks or `..`. Different projects can provide a different workflow at the same path. Inspect each project's files and commands before running them. Braki approval covers the whole run. Executables have your account's permissions.
- Use `input()` for parameters, `run()` for a fixed executable and `ask()` for human review. The graph supplies previous results as JSON on standard input. The example reads `changes` and returns `report.summary`, `report.tracked` and `report.untracked`. Keep user input out of command strings.
- To upgrade the SDK, edit the Braki revision in this package's `package.blood`, run `blood pkg update` here, inspect and commit both package files, test and rebuild the step. The editor and Braki CLI update independently. Changing just the graph needs no rebuild.
