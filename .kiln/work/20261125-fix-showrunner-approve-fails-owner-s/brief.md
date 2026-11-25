# Brief — fix: owner approvals fail in a real terminal

Follows `20261125-build-phase-5-docs-design-md` (PR #7, merged).

## What is asked

- The owner ran `showrunner approve` in their own terminal (zsh on WSL) and got: `this needs the owner, in your own terminal: …`. Owner approvals (`approve`, `consent faq-replies`, `brake clear`) cannot run anywhere.

## What I found

- `terminal_approval.open_terminal` calls `open("/dev/tty", "r+", encoding="utf-8")`. In text mode `"r+"` makes Python check seekability; a terminal is not seekable, so it raises `io.UnsupportedOperation: File or stream is not seekable.`, a subclass of `OSError`. The `except OSError` turns it into "no terminal".
- Reproduced under a real pseudo-terminal (`pty.fork`): text `"r+"` fails; `open("/dev/tty", "r+b", buffering=0)` wrapped in `io.TextIOWrapper(..., write_through=True)` opens, reads and writes.
- The unit tests replaced `builtins.open` or passed a fake terminal, so no test ever opened a real tty.
- Callers: `showrunner.py` lines 568, 1104, 1135 use `with open_terminal() as tty:` and need `write`, `flush`, `readline`, and the context manager; a `TextIOWrapper` gives all four.

## Decisions taken (auto mode; overridable)

- Open `/dev/tty` unbuffered binary read-write and wrap it in a UTF-8 `TextIOWrapper` with `write_through=True`. The "no terminal" error stays for a shell with no controlling terminal.
- The regression test runs `open_terminal()` in a child process under `pty.fork`, so it fails on the old code and passes on the new one.

## Still unknown

- None.

## Past learnings

- None: the project keeps no `.kiln/learnings/`.
