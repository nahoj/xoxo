It compiles and runs, but it makes xoxo slower. I don't recommend it.

What I ran: I compiled xoxo with Nuitka 4.4 in a separate venv in the scratchpad, using accelerated mode with --follow-imports. That compiles xoxo, xonsh, prompt_toolkit, jedi and the rest to C. Standalone mode needs patchelf, which isn't installed, but it compiles the same code. Both versions ran with the same Python 3.14, 8 runs each:

```
┌────────────────────────────────────────┬─────────┬─────────┐
│                                        │ CPython │ Nuitka  │
├────────────────────────────────────────┼─────────┼─────────┤
│ start-up (script containing just true) │ ~0.43 s │ ~0.54 s │
├────────────────────────────────────────┼─────────┼─────────┤
│ 3M-iteration loop in user code         │ ~0.62 s │ ~0.82 s │
└────────────────────────────────────────┴─────────┴─────────┘
```

Why it doesn't help:
- Start-up: about 350–400 ms of the ~430 ms is imports. Nuitka removes reading the .pyc files, but it loads a 93 MB binary and sets up the constants of every compiled module, which costs more than it saves.
- Execution: the user's xoxo code is compiled to Python and passed to exec at run time, so CPython's interpreter runs it either way. Nuitka could only speed up xoxo's own code, which spends its time on processes and I/O.
- Other drawbacks:
  - The build took 21 minutes on 8 cores, 7 of them on lsprotocol.types.
  - Nuitka rejects -c by default, so xoxo -c … fails unless you rebuild with --no-deployment-flag=self-execution.
  - Completion through jedi needs the stdlib's .py sources, which standalone mode doesn't ship.
  - xonsh imports some modules dynamically, and each would need to be declared to Nuitka.
