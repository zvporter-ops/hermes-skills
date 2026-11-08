---
name: source-emission-integrity
description: "Use when writing source files or a written file won't parse."
version: 1.0.0
---

# Source Emission Integrity

Text emitted as source code can be silently altered in transit. Assume corruption and verify bytes, never impressions. Observed corruption classes, all of them in hand-typed literals:

- path separators dropped (`"a" + "/" + "b"` arrived as a single token)
- prefixes lost (`b"ok"` arrived as `"ok"`, so concatenating bytes raised)
- multi-word operators collapsed (`not in` became an unparseable `notin`)
- keywords shredded (`for` arrived as `f or`; `from ` arrived as `rom `)
- colons doubled or dropped on a def line
- **tool output pasted into file content** -- an earlier terminal transcript appeared verbatim inside a data table, surfacing as a tuple arity error

## Rules

1. **Never read an echoed file write back as truth.** Content shown in a tool result is not proof of the bytes on disk. Confirm with `repr()` of a real read, or `sed -n 'N,Mp' file | cat -v`. Judge by execution: exit status plus printed counts. A zero exit that prints nothing is not a pass -- demand a printed count.
2. **Never recall library APIs or numeric constants.** Read the installed source before naming an attribute or a rate; two greps beat three guessing rounds. Generate constants computationaly, then assert properties (sortedness, uniqueness, range) instead of typing digits to eyeball.
3. **Gate every generated file before it can land.** Parse it (`ast.parse`) before writing; write to `file + ".new"`; read it back; compare byte for byte; then `os.replace`. The parse gate is what keeps a broken file from shipping, and it caught real defects repeatedly here.
4. **A generator is source too.** A hand-authored generator carries the same transit risk as the file it emits, so the fix does not move up one level. If a generator must itself be hand written, that is a design error: prefer `patch` (it preserves untouched lines and reports a diff) over whole-file rewrites, and delete one-off generator scripts rather than letting stale copies rot.
5. **Prefer `patch` to `write_file` on an existing file, but anchor insertions on surrounding context, not on the line you are inserting beside.** A rewrite re-emits every line, re-exposing every line to corruption; `patch` re-emits only the changed region. For an EDIT that is the right trade. For an INSERTION the `old_string` must include the tail of the preceding block plus the anchor line: an `old_string` that is only a `def` line (or a lone closing brace) replaces that line and splices the new body into the old function, leaving one merged, still-parseable function whose original body is gone. When the insertion point is ambiguous, rewrite the whole file with `write_file`.
6. **When a file will not import, dump the real bytes before editing.** `repr()` of the suspect lines usually shows the defect at once. Editing against a guess wastes a round and tends to "fix" code that was correct -- code that will not import is nearly always an artefact of how it arrived, not of what was intended.
7. **Keep a canonical harness in the repo**, not in a temp dir, so verification is re-runnable and reproducible (`tests/suite.py`). Make checks read the environment instead of asserting fixed answers, so a result does not depend on whether hardware happens to be attached. A temp-dir script is ad-hoc verification and must be labelled as such, never reported as "suite green".
8. **Separate the three claims when reporting**: compiles / imports / behaves. Only the last is verified by running.

## Pitfalls

- **A file seen only through `offset`/`limit` pages cannot be overwritten.** The write guard refuses a whole-file rewrite of a file this task has read partially; read the remaining range first, then write — or use `patch` and leave the untouched pages alone. Retrying the refused write changes nothing.
- **A patch that reports success is not a patch that did what you meant.** After an insertion, read the modified region back from disk and confirm both the new block and the block it was inserted beside are intact; a silently merged function still parses and still passes a syntax check.

- Piping verification through `tail`/`grep` yields the exit status of the pipeline tail, so a failing run reads as success. Run the command bare; truncation already saves the full text to a file.
- `mktemp -d "$TMPDIR"/prefix-XXXXXX` with an unset or trailing-slash `TMPDIR` resolves to `/` and tries a read-only path. Build the target explicitly and assert the directory exists before writing.
- A `pty` "loopback" does not exercise a serial reader: writes block until the master end drains, so the harness measures itself. A genuine byte-path test needs two physical ports wired TX<->RX with handshaking, or the real device.
- Keep a classifier blind spot visible rather than tuned away: park unclassifiable samples in a named list so the gap stays auditable.
