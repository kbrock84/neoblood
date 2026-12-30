# Workflow builder reference

[Back to Neoblood](../README.md#build-a-workflow-with-an-agent) · [Builder diagram](diagrams/builder.braki.svg) · [Diagram source](diagrams/builder.braki)

Use **Ctrl-H** to focus the graph and **Ctrl-L** or **i** to return to chat. Press **Ctrl-G** to zoom chat. On the first input line, press **Up** to read the transcript. Move and copy with Vim keys, then press **i** to resume your draft. In Normal mode, `:q` protects unsent text and `:q!` discards the current prompt. The editor's `:qa` and `:wqa` also work here. Both keep unsent drafts open. From the editor, use **Space af** to reopen the workspace, **n** to cycle to the draft and **i** to resume.

The right pane uses the chat history, Markdown and input controls. In Insert mode, type `/` at a word boundary to pick an advertised skill or `@` to insert a file path. Esc keeps the literal text. The designer receives the text of the prompt. Selecting a path does not attach the file or give the designer access to the workspace.

## Correcting a draft

Neoblood shows live steps while the designer writes them. If it detects a malformed record, an invalid stage or a recognized Braki syntax error, it removes the rejected preview. It sends the location and reason back to the same ACP session for one complete replacement. This request can be billable. You can keep typing while it works. The correction must pass the same checks, including explicit model and effort requirements. It never starts a workflow.

Cancellations, unavailable tools or models, connection failures and unknown diagnostics do not trigger another request. If a correction fails, the chat keeps the diagnostic. Press **i** to revise your request or **Ctrl-H** then **p** to reopen the previous checked plan. Failed answers do not replace the conversation used to build the next prompt.

## Designer and workflow models

The **designer** is the ACP process you choose after **Space wb**. Its job is to answer questions and propose workflows. Configure ACP commands in `~/.config/neoblood/tools.json` under `agents`. In Normal mode, use **Space aj** or `:designer` to switch providers. Your next send shares the request, up to eight successful exchanges and the last checked plan with that provider. Start a separate workflow with **Ctrl-H** then **b** for a fresh conversation.

Use **Space am** or `:model` and **Space ae** or `:effort` to configure the next turn. Changing providers clears these choices. The picker opens a private ACP session to read the advertised values without sending a prompt. Selecting a model clears the effort. Ask for effort again to see the new model’s choices. Select **Provider default** to clear a selection.

The header shows the current turn’s reported settings. The composer shows the requested settings for the next send. Each send reconnects, checks support and applies the exact model before the effort. If either choice disappears or ACP rejects it, Neoblood stops before sending the message. A provider that advertises no controls can still use its own defaults.

The **workflow harness** is the CLI that performs a particular agent step. From the builder prompt press **Ctrl-H**, then **v** for step models. You can also use `:harnesses` in Normal mode.

### Gemini in the builder

Run `agy login` in your terminal. Choose **Gemini (agy)** in the designer picker if you want Gemini to write the workflow. To run steps with Gemini, open the step picker with **v** and press **Ctrl-G** or use `:harnesses agy` in Normal mode. This calls `braki harnesses --sync-agy --json`. Filter for `gemini` and choose a model and effort. **Ctrl-A** applies a choice to every agy step.

Braki saves the list in `~/.braki/agy-models.json` by default. A manual `agy` list in `models.json` takes precedence. Braki looks up `agy` on PATH independently of the `agents.agy` setting. Omit model and effort to use the CLI default, which may be another model family. For a specific Gemini model, choose an ID shown in your list. For example, an account with Gemini Neon can run

```braki
review = agy("Check coverage", "Read the tests and describe one missing case.")(model gemini-4-neon, effort low)
```

### Use GPT-6 Luna for all Codex steps

1. In the step picker press **Ctrl-R** to refresh from Codex. You can also use `:harnesses sync`. This asks the installed Codex CLI for its model list without starting an agent turn.
2. Filter for `gpt-6-luna` and choose a row, with an effort if desired. Codex is the `gpt` harness in Braki. Choose the exact ID if several models share the name Luna.
3. Press **Ctrl-A** to insert a requirement for every GPT step, or **Enter** for a single matching step. Both leave the prompt editable. Describe the workflow and press **Enter** to send.

For example, `Use gpt (model gpt-6-luna, effort high) for every gpt step.` requires at least one GPT step. Every GPT branch and join must use that setting. Other harnesses and local commands keep their own settings. If the designer changes a required choice, the builder stops before accepting the draft. After a clarification it restores outstanding choices in the reply. Edit or remove the inserted sentence to release the requirement.

| Braki tool | Local program | Settings |
| --- | --- | --- |
| `run` | Executable named by the step | No model, effort or agent edit flag |
| `gpt` | `codex` | Exact model ID and optional supported effort |
| `claude` | `claude` | Exact model ID and optional supported effort |
| `grok` | `grok` | Exact model ID and optional supported effort |
| `agy` | `agy` | Gemini via Antigravity. Press Ctrl-G in the step picker to refresh models |
| `opencode` | `opencode` | Use `provider/model`. Effort selects a variant |

Run `braki harnesses --json` to inspect installed programs and the local catalog. The builder requires a Braki version with that command and `run --plan --verify`. Run `make` in the Neoblood checkout to build the pinned tools.

When a workflow approval is too long for the run view, press **p** to read the full request. Use **Space** for the next page and **k** to go back. On the last page, press **y** then **Enter** to allow once. Press **d** to decline or **Esc** to leave it pending.

### Local model catalog

The CLI equivalent of **Ctrl-R** is `.blood/bin/braki harnesses --sync-codex --json` from the checkout. Braki saves the result in `~/.braki/codex-models.json`, or under `$BRAKI_HOME`. Normal inventory and plan checks use the saved list offline. A manual `gpt` entry in `models.json` takes precedence over the refreshed list, even if empty.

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
- Use unique IDs matching `[a-z][a-z0-9_]{0,30}`, single-line names up to 256 UTF-8 bytes and nonempty single-line commands or prompts. Unicode is supported. Omit tabs and control characters. Keep the whole response within 32 KiB.
- Use a literal executable and arguments for `run`. Avoid shell syntax, pipelines and redirects. Refer to earlier results as `${check}` in agent prompts. Set `"edit":true` only for explicitly requested agent edits.
- A streamed preview cannot start a run. Braki verifies a complete plan without executing it. The editor checks the exact source again when the user requests a run and requires separate one-time consent for the run and every step.
