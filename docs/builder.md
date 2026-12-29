# Workflow builder reference

[Back to Neoblood](../README.md#build-a-workflow-with-an-agent) · [Builder diagram](diagrams/builder.braki.svg) · [Diagram source](diagrams/builder.braki)

Use **Ctrl-H** to leave the prompt and **i** to return. In Normal mode, `:q` protects unsent text and `:q!` discards the current prompt. The editor's `:qa` and `:wqa` also work here. Both keep unsent drafts open. From the editor, use **Space af** to reopen the workspace, **n** to cycle to the draft and **i** to resume.

## Designer and workflow models

The **designer** is the ACP process you choose after **Space wb**. Its job is to answer questions and propose workflows. Configure ACP commands in `~/.config/neoblood/tools.json` under `agents`. With the prompt in Normal mode, use `:model` or `:effort`. The picker opens a private ACP session to read the advertised values without sending a prompt. Selecting a model clears the effort. Ask for effort again to see the new model’s choices. Select **Provider default** to clear a selection.

The header shows the current turn’s reported settings. The composer shows the requested settings for the next send. Each send reconnects, checks support and applies the exact model before the effort. If either choice disappears or ACP rejects it, Neoblood stops before sending the message. A provider that advertises no controls can still use its own defaults.

The **workflow harness** is the CLI that performs a particular agent step. Use `:harnesses` in the prompt or `v` in graph review to insert a choice into the editable message. Enter in the picker only inserts text. The builder checks that each unchanged inserted sentence has a matching step in a proposed workflow. After a question or explanation, the builder puts outstanding choices back in the editable reply until a plan satisfies them. Edit or delete a sentence to release that requirement.

| Braki tool | Local program | Settings |
| --- | --- | --- |
| `run` | Executable named by the step | No model, effort or agent edit flag |
| `gpt` | `codex` | Exact model ID and optional supported effort |
| `claude` | `claude` | Exact model ID and optional supported effort |
| `grok` | `grok` | Exact model ID and optional supported effort |
| `opencode` | `opencode` | Use `provider/model`. Effort selects a variant |

Run `braki harnesses --json` to inspect installed programs and the local catalog. The builder requires a Braki version with that command and `run --plan --verify`. Run `make` in the Neoblood checkout to build the pinned tools.

When a workflow approval is too long for the run view, press **p** to read the full request. Use **Space** for the next page and **k** to go back. On the last page, press **y** then **Enter** to allow once. Press **d** to decline or **Esc** to leave it pending.

### Local model catalog

Use `~/.braki/models.json` or `$BRAKI_HOME/models.json` when that variable is an absolute path. Replace these example IDs and effort levels with values supported by the installed CLI and account. Leave out tools you do not configure.

```json
{
  "gpt": [{"id": "your-model", "efforts": ["low", "high"]}],
  "opencode": [{"id": "provider/your-model", "efforts": ["high"]}]
}
```

For a hand-edited draft the corresponding Braki agent step can look like this.

```braki
review = gpt("Review", "Review the diff")(model your-model, effort high)
```

Without catalog entries, installed CLIs still offer their defaults. Omit both settings to use those defaults. An explicit effort requires a model. Local preflight checks the program and configuration. It cannot guarantee account access, quota or a successful response. Verify the account separately in the provider CLI.

## Protocol for ACP designers

Each request arrives in a fresh temporary directory with no attached buffer or project path. It includes the installed harness list, up to eight previous successful user and assistant exchanges, the most recent checked source if available and the current message. It can include model IDs from the local catalog. Never execute commands, request tools or modify files.

Return JSON Lines, one complete object per line, without Markdown. For a question, explanation or unavailable setting, return just one message. Keep it under 2 KiB.

```json
{"message":"Should the reviewer inspect the staged changes or the entire diff?"}
```

For a proposed workflow, return a brief message followed by the **complete** replacement. The example assumes the installed list includes `gpt` and the sample catalog above.

```jsonl
{"message":"The review now waits for the diff check."}
{"stage":1,"id":"check","name":"Check diff","tool":"run","text":"git diff --check"}
{"stage":2,"id":"review","name":"Review","tool":"gpt","model":"your-model","effort":"high","text":"Review the diff using ${check}."}
```

- Look up each tool, model and effort in the supplied installed list. Preserve requested settings. Ask before substituting a different tool, default, model or effort.
- Use consecutive stages 1–5, with 1–4 independent steps in each. Each stage waits for the entire previous stage. Use a single join immediately after a fork if steps follow.
- Use unique IDs matching `[a-z][a-z0-9_]{0,30}`, printable ASCII names up to 24 characters and printable ASCII commands or prompts up to 150 characters. Keep the whole response within 32 KiB.
- Use a literal executable and arguments for `run`. Avoid shell syntax, pipelines and redirects. Refer to earlier results as `${check}` in agent prompts. Set `"edit":true` only for explicitly requested agent edits.
- A streamed preview cannot start a run. Braki verifies a complete plan without executing it. The editor checks the exact source again when the user requests a run and requires separate one-time consent for the run and every step.
