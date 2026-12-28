# Find and replace

In a file or a chat draft, press Esc to return to Normal mode. Search with `/pattern` or `?pattern`, then use `n` and `N` to move between matches. Type a substitution and press Enter to apply it. In a chat, this edits the draft. A separate Enter in Normal mode sends it.

| Task | Keys |
| --- | --- |
| Replace the first match on the current line | `:s/old/new/` |
| Replace every match on that line | `:s/old/new/g` |
| Change a whole word throughout the file | `:%s/\<old\>/new/g` |
| Count matches without editing | `:%s/old//gn` |
| Confirm each match, ignoring case | `:%s/old/new/gic` |
| Reuse your last search | `:%s//new/g` |
| Replace on lines 4 through 12 | `:4,12s/old/new/g` |
| Change this line and the next two | `:.,.+2s/old/new/g` or `:s/old/new/g 3` |
| Use marks or search boundaries | `:'a,'bs/old/new/g` or `:/START/,/END/s/old/new/g` |
| Change a path without escaping slashes | `:%s#/tmp/old#/var/new#g` |
| Swap two captured words | `:%s/\(\w\+\), \(\w\+\)/\2 \1/g` |
| Wrap each match | `:%s/TODO/[&]/g` |
| Trim trailing spaces and tabs | `:%s/\s\+$//e` |
| Split a line at commas | `:s/,/\r/g` |
| Join across a line break | `:%s/end\nstart/end start/g` |
| Increment numbers | `:%s/\d\+/\=submatch(0)+1/g` |

## Select a range

Press `V` and extend the selection with motions. Press `:` and the prompt will already contain `:'<,'>`. Append `s/old/new/g`. Upward selections work too.

A character selection with `v` also addresses **whole lines**. To restrict the start of each match to the highlighted characters, append `s/\%Vold/new/g`. The last selection is also available through `'<` and `'>` after Esc.

## Review changes

On buffers up to 64 KiB the editor previews up to 256 replacements while you type. Green shows new text, red shows deletions and `↵` marks an inserted line break. Esc cancels the command. Larger buffers still support confirmation with `c`.

During confirmation, `y` replaces one, `n` skips one, `a` accepts the rest and `l` accepts this one and stops. Press `q`, Esc or Ctrl-C to stop and keep accepted changes. Press `u` once to undo the command or Ctrl-R to redo. Save a file with `:w`.

Use the arrow keys, Home, End, Backspace and Delete to edit the command. Ctrl-U clears to the prompt and Ctrl-W deletes the previous word. Ctrl-R followed by Ctrl-W inserts the word under the cursor. Ctrl-R followed by `/` inserts the last search. Ctrl-R followed by `"` inserts the unnamed register. Paste and register insertion accept a single line.

## Patterns and repeat commands

- `:s` and `:&` reuse the previous substitution without flags. `:&&` retains flags. `:~` uses the latest search with the previous replacement. `g&` repeats across the file using the last search and flags. History belongs to the current buffer.
- `g` selects all matches per line. `i` and `I` choose insensitive or sensitive matching. `e` silences a missing match. `p`, `#` and `l` display the last changed line as plain, numbered or list text. `r` uses the last search. A leading `&` in the flags reuses previous flags.
- Use `\V` for literal text, `\v` for very magic grouping and alternatives, `\c` or `\C` for case, and `\zs` or `\ze` for the match boundaries. `:smagic` and `:snomagic` set the initial mode. The matcher also supports common character classes, bounded and lazy repeats, backreferences and lookarounds.
- In replacements, `&` and `\0` insert the match, `\1` through `\9` insert captures, and `~` reuses the last replacement. `\u` and `\l` change one character. `\U` and `\L` change a run until `\E` or `\e`. Escape a literal delimiter or ampersand with a backslash.

## Scope

The native Blood implementation uses a Vim pattern translator. Neovim is only needed for comparison tests. The editor supports text files up to 1 MiB. Use `\r` to split a line. Binary NUL replacements, Ex command pipelines and the full Vimscript runtime are outside this implementation.

A replacement starting with `\=` accepts quoted strings, integer arithmetic, concatenation, `submatch(0)` through `submatch(9)`, `line('.')`, `col('.')`, `toupper`, `tolower`, `trim`, `strlen`, `strchars`, `str2nr`, `repeat` and simple `printf` formats with `%s` and `%d`. For example, `:%s/foo/\=printf('%03d',line('.')) . '-' . submatch(0)/g` adds a line number. Unsupported calls and excessive expression work abort the change.

[![From a search or selection to one undoable edit](diagrams/substitute.braki.svg)](diagrams/substitute.braki)
