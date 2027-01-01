# Wishes to discuss (2027-01-01)

What a session with the PO found and that the tasks (M88 to M91), decisions and docs will not hold. A snapshot.

## `( … )` alone in a thread

Probed in a terminal, with a command run from a thread:

- `fzf` and ^C work when nothing else owns the terminal.
- ^Z does nothing: no suspension. Today `( vim f )` suspends into `jobs`, and the subshell fails with 148.

So `(cd d && vim f)` would lose ^Z. For `$(…)` that is bash's behaviour, hence M91; for `( … )` it is not.

Options:

- keep `( … )` on the main thread (M91 as is). Preferred: it is where job control matters.
- move it and accept the loss.
- move it and give thread-run subshells job control: a real design, if possible at all without a fork.

Related: an alias already behaves differently alone (main thread) and as a stage (thread). Moving more forms to threads spreads the stage's behaviour.

## A closed form for an uncaptured job

M90 makes it more useful: an unread `!(server)` now blocks. `![server &]` reads well: `![…]` captures nothing, `&` means a job. Against it, `![…]` would not always be a `Result`, though the `&` is in sight.

## `Job` and `Result`

Keep them apart: a `Result` is a finished value with a status and a truth value, a `Job` is not. A `Job`'s `.json()` is only short for `.wait().json()`.

## Auto-`await`

Propagating `async` is not sound in Python: whether a call gives an awaitable is known only when it runs. A narrow version is: at top level (prompt, script), a statement whose value is a coroutine runs it to completion on a loop of the session; inside `async def` nothing changes. It needs its own design (what `gather(a(), b())` does, a loop that is already running).

## Decorator aliases by hand

Until M88, and for what it does not cover: `@error_ignore` and `@error_raise` can be function aliases (`r = ![@(args)]`, plus `r.check_returncode()` for the second). The first loses the status, as `cmd || true`.
