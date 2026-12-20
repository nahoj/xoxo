# Completion study for xoxo (against SPEC draft 0.4)
VERDICT: FEASIBLE

- The spec's rule 1 holds for completion: in every position class I walked through (§3 below, 64 cases), the candidate kind can be read from the text before the cursor plus the top-level default (`@@`/`$$`). It never depends on PATH, the Python namespace, aliases or the filesystem.
- One bounded exception: the first word of a top-level statement may turn into a P assignment target once ` = ` is typed (`OPEN-1`). Completion treats that word as a command. This is predictable and costs little.
- One gap in rule 1 needs a spec change, but it does not block completion. "P is the running interpreter's Python" makes string/f-string lexing, and therefore where `@(…)` ends, depend on the Python version. The fix is to pin P lexing like the keyword list. Four more spec edits are clarifications. All are in the table in §3.4.
- xonsh is unpredictable and slow for one main reason: it does not know the mode. It asks 14 chained completers. It runs bash, man and Python-name completion on the same line. It decides "is this Python?" from PATH, the namespace and the filesystem. It evaluates user code to complete attributes. It sorts Python candidates by the *command* prefix. I measured `if x > os.pa<Tab>` at 51 ms and `x = os.pa<Tab>` at 224 ms: bash and man run on Python code before the Python completer answers.
- Architecture (§4): one hand-written pushdown scanner that the compiler and completion share. It produces a typed context. A static routing table sends each context kind to exactly one provider set. Python completion uses static attributes (`getattr_static`) and later jedi in safe mode. External providers run behind persistent coprocesses (fish measured at 2–25 ms warm, against 60 ms per spawn). Insertion uses xoxo's own quoting. Everything is tested from a `text|cursor → context` table plus property tests.

---

## 1. Criteria

### 1.1 Predictable: testable definitions

| # | Criterion | Test |
|---|---|---|
| P1 | **Kind determinism.** The context kind (command name, command arg, redirect target, env var, P expression, …) is a function of the buffer text before the cursor and the top-level default mode only. It does not depend on PATH, aliases, the Python namespace, cwd contents, history or timing. Exception, declared: `OPEN-1` (§3.2 row 4). | Run the context table under several runtime states (empty PATH, namespace defining `ls`/`git`/`l`, alias `g=git`, cwd with or without the prefix dir): the contexts are identical. |
| P2 | **No code execution.** Completion never calls user code: no calls, property getters, `__getattr__`, `__getitem__` or `__dir__` overrides, and no imports of modules that are not yet imported. It may read namespace bindings, env values and the filesystem. It runs only the completion helpers configured for the routed command (carapace, fish, bash). | Namespace of trap objects whose dunders and properties raise or record. Completion returns candidates and no trap fires. |
| P3 | **Kind purity.** One candidate kind per position. The listed union positions are the only exceptions: statement start = commands ∪ Python keywords; command arg = provider values ∪ paths *as the provider declares*. Python names never appear among paths or commands, and paths never appear in a P expression unless the cursor is inside a P string. | Table: each case asserts the set of candidate kinds. |
| P4 | **Set determinism.** The same text, cwd, env, namespace and provider outputs give the same candidate set. Time budgets never silently shrink the set: a slow or failed provider shows an explicit marker (`git: timed out`). Any fallback tier (e.g. fuzzy when no prefix match) is fixed and visibly marked. | Fake providers with delays and failures. |
| P5 | **Stable order.** The sort key is a documented function of (candidate, prefix, kind). It does not depend on provider completion order, set or hash iteration order, or the prefix of some other context. | Shuffle provider outputs: same order. |
| P6 | **Prefix matching by default.** Prefix match, optionally smart-case. Substring and fuzzy matches appear only when enabled, as a separate tier ranked after all prefix matches. | Table. |
| P7 | **Correct insertion.** After accepting a candidate, the compiler expands the word to exactly the intended value (file name, branch, …). Insertion keeps the quote style the user opened. A directory keeps the quote open and adds `/` with no space; a finished word gets its closing quote and one space. | Hypothesis round-trip over hostile file names × quote contexts (§4.7). |
| P8 | **Incomplete input.** Unclosed quotes, brackets or `$(`/`@(` earlier in the buffer, or auto-inserted closers after the cursor, do not change the context: `ls @(os.pa|` and `ls @(os.pa|)` give the same result. | Table pairs. |
| P9 | **No mode leakage.** Inside nested regions only the innermost mode counts: `echo "@(f"{$(ls \|> .sp\|`" gives `str` attributes. | Table. |

### 1.2 Fast: budgets

Measured references are in §2.2. "Warm" means after background warm-up (§4.6).

| # | Budget | Rationale |
|---|---|---|
| F1 | Context analysis ≤ 1 ms p99 for a 2 kB buffer; it runs on every keystroke and can share the highlighting scan. | Fits easily in a 16 ms frame. xonsh's PLY context parse is already 0.2–0.5 ms warm, so analysis is not where the time goes. |
| F2 | Tab → menu for in-process kinds (commands, paths in a directory of ≤ 1k entries, env vars, P names and static attributes): p95 ≤ 30 ms warm. | xonsh takes 40–70 ms for a command name, 75 % of it in per-candidate config lookups. |
| F3 | Tab → menu for an external provider: p95 ≤ 100 ms warm. Show a spinner after 100 ms. The hard timeout is configurable (default 2 s) and ends in an explicit marker. | Persistent fish: 2–25 ms. carapace subprocess: 40–100 ms. |
| F4 | jedi-backed P inference: p95 ≤ 150 ms warm. The first one, cold, ≤ 300 ms. | jedi: import 56 ms, first completion 92 ms, warm 1–50 ms, cold stdlib inference up to 553 ms. |
| F5 | No completion work before the first prompt. Warm-up runs in the background after the prompt is idle. First Tab ≤ 200 ms. | xonsh `Completer()` plus completer loading: ~330 ms cold. |
| F6 | Typing is never blocked. Completion runs off the UI thread; stale results are dropped by buffer generation. Complete-as-you-type, if enabled, covers in-process kinds only. | xonsh `COMPLETION_IN_THREAD` defaults to False, so a 224 ms Tab freezes input. |
| F7 | No wasted work: only the providers routed for the context kind run. | xonsh spawns bash on Python lines. |

---

## 2. Diagnosis of xonsh (0.25.0 installed; sources at `../xonsh` b3c9e1e3)

### 2.1 Where it is unpredictable

| Problem | Mechanism (source) | Evidence (measured with `bench*.py` scripts, no rc) |
|---|---|---|
| Mode is guessed, and the guess reads runtime state | `CompletionContextParser.p_context_command` gives the first command *both* a `CommandContext` and a `PythonContext`. `complete_python` then bails out if `first in XSH.commands_cache and first not in ctx` (`completers/python.py`). xontrib-jedi also bails if `os.path.isdir(dirname(prefix))`. | The same text completes differently depending on PATH, the namespace and the cwd. |
| Kinds mixed in one menu | `complete_base` merges `complete_python`, `complete_command` and paths at arg 0. | `l<Tab>` gives 548 candidates: `LookupError`, `lambda`, `len`, `l2ping`, `lame`, … |
| Order-dependent chain | 14 completers. Non-exclusive ones run, then the first *exclusive* completer that returns something wins (`generate_completions`). Plugins insert at `start`, `<python`, `end`. `on_completer_filter` can veto. The carapace snippet raises `StopIteration` when empty, which **aborts the whole chain** (no path fallback). | Which source answers depends on whether an earlier one happened to return something (`ls -l`: bash returned 0 in 50 ms, then man answered). |
| Completion parser ≠ execution parser | A separate PLY grammar with heuristics (`and`/`or` tokens, paren-count hacks) and no knowledge of Python statements. | `if x > os.pa` is analysed as command `if` with args, so bash and man run on it. |
| Runs user code | `attr_complete` → `_safe_eval(expr)`, then `_safe_eval(f"{expr}.{opt}")` for **every** attribute. jedi defaults to `allow_unsafe_interpreter_executions = True` (runs descriptors and `__getitem__`). `python_signature_complete` evaluates the callee. | `a.p.<Tab>` ran property `A.p` 12 times. |
| Order depends on the wrong prefix | `complete_from_context` sorts by tier against `completion_context.command.prefix`, even for Python candidates. | `x = os.pa` puts `os.pathsep[` before `os.PathLike`; `print(os.pa` puts it after. |
| Silent fuzzy and substring | Env vars match by substring. The path completer falls back to substring, then subsequence, then Levenshtein when the prefix match is empty. | `echo $HO` → `$PYTHONUNBUFFERED`, `$XAUTHORITY`, `$JAVA_HOME` among the results. |
| Wrong insertion | `attr_complete` appends `[` to any `Sequence` and `(` to callables. Paths are quoted with Python literal rules (`r'…'`, `"…"`). carapace's xonsh output arrives pre-quoted with closing quote and space (ws/NOTES path-completion recap). | `os.pardir[`, `os.pathsep[` (str is a Sequence). A Python-style `"a$b'c"` would substitute `$b` under xoxo rules. |
| Line rewritten by runtime state | `PromptToolkitCompleter.get_completions` runs `XSH.aliases.expand_alias(line)` before analysis. | The context depends on the alias table. |

### 2.2 Where it is slow

| Case (warm unless noted) | Total | Where the time goes |
|---|---|---|
| `xonsh.main.setup` / `Completer()` + completer load (cold) | 350–430 ms / ~330 ms | PLY tables, env, lazy modules |
| Context parse | 7 ms cold, 0.2–0.5 ms warm | not the bottleneck |
| `ec`, `ls`, `l` (command name) | 40–70 ms | `get_filter_function()` called once per PATH entry (5,269×), each doing `XSH.env.get` (cProfile: ~75 %) |
| `x = os.pa` (first) | 224 ms | 13 completers in turn; bash **subprocess** and man run on Python code |
| `if x > os.pa` | 51 ms | same, warm |
| `ls @(os.pa` | 2 ms | the context is unambiguously Python: only `python` runs |
| `ls -l` | 53–172 ms | bash spawn (`bash -c` with completion script sourced on **every** Tab) + man parse |
| `git ch` | 20–28 ms | xompletions git module |
| carapace (`carapace git export git ch`) | 40–100 ms | process spawn per Tab; no daemon (its `mcp` mode also spawns per request) |
| fish one-shot `fish -c 'complete -C …'` | 60 ms | process spawn |
| fish **persistent** loop (`while read -l line; complete -C "$line"; …`) | 2–25 ms (107 ms for `man prin`) | in-process completion functions, cached |
| jedi | import 56 ms; first `os.pa` 92 ms, then 4 ms; `os.path.jo` 31 ms; `pathlib.Path('.').rea` 553 ms cold | parso and inference, not cached across sessions |

Main lesson: `ls @(os.pa` costs 2 ms because the mode is certain. Most of xonsh's latency comes from not knowing the mode, which makes it run every completer, plus spawning bash per Tab. An unambiguous grammar removes the first cost by construction.

### 2.3 What to reuse from xonsh

| Reuse | Don't reuse |
|---|---|
| `commands_cache` (PATH index, alias awareness); `XSH.env` (env var list and docs); `xompletions` per-command modules, through a `CommandContext` adapter (later); `bash_completions()` as a one-shot bash bridge | `Completer` / `generate_completions` (exclusive-chain semantics); `CompletionContextParser`; `complete_base`; `complete_python` (evaluates code; xonsh syntax); xontrib-jedi (rewrites xonsh syntax, unsafe jedi); `PromptToolkitCompleter` (alias expansion, sort); path quoting (Python literal rules) |

Building xonsh's `CompletionContext` (the plan in the first-session notes) remains useful as a **compatibility adapter** for third-party command completers. It should not be the core: the context model must distinguish more kinds (§4.1), and the dispatcher must not be xonsh's chain.

---

## 3. Does the spec make this achievable?

### 3.1 What the analysis needs from the language

- **A pushdown lexer is enough.** Every mode decision in §1, §2, §3.2, §5, §7 and §10 is made by a left-to-right scan with a stack of frames (U list, U word, `'…'`, `"…"`, `$(`, `?(`, `@(`, `${`, group, P expression with bracket depth, P string or f-string field, compound header). No full parse is needed for completion. The context at the cursor is the top frame plus the current word or expression.
- **Error tolerance comes free.** Unclosed constructs just leave frames on the stack. The P side is handed to parso or jedi, which are error-tolerant.
- **Bounded look-ahead only:** `OPEN-1` (one word), capture vs redirect target (decided by what follows; completion treats it as a target), `|$` followed by a space vs `|$NAME`, `?>` preceded by whitespace (looks back, not ahead), and a header `:` followed by whitespace or end of line.
- **Session state:** only the top-level default (`@@`/`$$`, `OPEN-F`), which the shell already exposes.

### 3.2 Walk-through by position (`|` = cursor)

Kinds: `CmdName`, `CmdArg(cmd, argv, i)`, `Redir`, `EnvAssignVal`, `EnvVar`, `User`, `Py(name|attr(base)|import|kwarg)`, `PyStrPath`, `None`.

| # | `text\|` | Context → candidates | Spec basis / remarks |
|---|---|---|---|
| 1 | `\|` (top level) | CmdName → commands, aliases, builtins, + Python keywords | §2 table. Keywords switch the mode, so they belong here (union position). |
| 2 | `im\|` | CmdName → `import`, `imv`, … | Keyword list is fixed (§2), so the union is predictable. |
| 3 | `if\|` | CmdName → `if`, `ifconfig`, `ifup` | A word equal to a keyword becomes P only once followed by whitespace. |
| 4 | `fo\|` (user will type ` = 1`) | CmdName → commands | `OPEN-1` needs one word of look-ahead. Completion uses the prefix, so this is a command. Editing an existing `fo\|o = 1` mid-line is the one place the suffix matters; the analyzer may apply OPEN-1 to the whole current statement. **Declared exception.** |
| 5 | `x = os.pa\|` | Py attr(os) → `path`, `pardir`, … | ` = ` already typed. |
| 6 | `os.pa\|` (top level, U default) | CmdName → no candidates | Correct by spec: P needs `@ ` or `@@`. |
| 7 | `@ os.pa\|` / `@@`-default `os.pa\|` | Py attr(os) | `@@` comes from session state (§3.1). |
| 8 | `type \|`, `match \|` | Py name | Soft keywords mean P (§2); `$ type ls` for the builtin. |
| 9 | `git ch\|` | CmdArg(git, i=1) → provider(git) | |
| 10 | `git commit -m "fix\|` | CmdArg inside `"`, i=3 | Provider gets the unquoted prefix and the quote. |
| 11 | `ls 'my d\|` | CmdArg → paths; `'my dir/` stays open | §5.2 single quotes literal. |
| 12 | `echo $HO\|` | EnvVar → `$HOME`, `$HOSTNAME` (prefix) | §5.1. |
| 13 | `echo "$HO\|` / `echo ${HO\|` | EnvVar (dq) / EnvVar (braced; insert `}`) | §5.2, §5.1. |
| 14 | `echo '$HO\|` | CmdArg → provider or paths, **no** env vars | Literal. |
| 15 | `echo ${HOME:-\|` | CmdArg-like value → paths | §5.1 default part. |
| 16 | `echo @(os.pa\|` / `…@(os.pa\|)` | Py attr(os) | §5.1 `@(`; P8 pair. |
| 17 | `echo "n=@(len(to\|` | Py name | §5.2 scanning restarts in `@(`. |
| 18 | `echo "$(git log -1 --format="%\|` | CmdArg(git) inside `"`, inside `$(`, inside `"` | §5.2 nested quotes. Needs the frame stack. |
| 19 | `ls > ou\|`, `ls 2>> \|`, `cat < \|` | Redir → paths only (no provider) | §5.4. |
| 20 | `make 2> \|` | Redir → paths | Capture vs target is decided by what follows (§4.3); a typed word is a target, so offering paths is right. |
| 21 | `FOO=\|` | EnvAssignVal → paths | §3.1 `env_assign`. |
| 22 | `FOO=bar gi\|` | CmdName | Command position moves past `env_assign*`; providers get argv without the assignments. |
| 23 | `sudo gi\|`, `time gi\|` | CmdArg(sudo) → provider (carapace sudo nests) | Wrapper handling belongs to the provider, not the language. |
| 24 | `ls \| gr\|`, `ls \|& gr\|`, `make && \|`, `(cd sr\|` | CmdName / CmdName / CmdName / CmdArg(cd) | §1, §3.1 in U. |
| 25 | `ls \|$PA\|` | EnvVar (a command named by `$PAGER`) | §3.2: `\|$` is the operator only before whitespace. |
| 26 | `ls \|$ \|` | CmdName | |
| 27 | `ls \|> .sp\|`, `ls \|> it.sp\|` | Py attr(base=str) → `split`, `splitlines` | §6.2. The value of a U stage before `\|>` is `str` (§3.2), so the type is known statically. |
| 28 | `ls \|> .splitlines() \|> it[0].st\|` | Py attr(base=str via list[str]) | Needs inference (jedi on shadow Python, §4.4). Cheap path: unknown, no candidates. |
| 29 | `make 2> ?> .e\|` | Py attr(base=Result) → `err` | §4.3, §13 `Result` attributes are static. |
| 30 | `x \|> .\|` (x a P name) | Py attr(base=value of x, read with `getattr_static`) | Reads a binding; no call. |
| 31 | `foo() \|> .\|` | Py attr(base=return of foo) | jedi only (no call). |
| 32 | `ls \|> f \| gr\|` | Py name (bitwise or!) | §3.1: after `\|>` the stage is P, and `\|` inside it is `\|`. Predictable but a trap. Users write `\|$ grep`. |
| 33 | `@ rows \|> json.dumps \|$ jq \|` | CmdArg(jq) | §3.2. |
| 34 | `x = ?(git st\|`, `print($(ls \|> .sp\|` | CmdArg(git) / Py attr(str) | §4.1, nesting. |
| 35 | `n = $(git rev-list --count HEAD \|> in\|` | Py name | |
| 36 | `if $ git diff --qu\|` | CmdArg(git) | §7 open form in header. |
| 37 | `if $ git diff --quiet: pr\|` | Py name | §7: `:` + whitespace ends the command. The body is in a block, so P. |
| 38 | `if $ scp host:\|` | CmdArg: the `:` is at the end of the prefix, not followed by whitespace yet, so it is a word char | One-char look-ahead. Choose the word reading, so `host:` completes. |
| 39 | `for f in files: wc\|` | Py name → nothing useful | §2: one-line bodies are blocks, so P. Predictable but a **UX trap**: the "statement without effect" error appears later. |
| 40 | `for f in files: $ wc -l @(f\|` | Py name incl. `f` | Needs names bound in the buffer (parso), not only the namespace. |
| 41 | multi-line `for h in hs:⏎    $ ssh @(h) up\|` | CmdArg(ssh) | Indentation → block → P default; `$ ` → U. |
| 42 | `make && @ noti\|` | Py name | `OPEN-J` (either reading is lexical). |
| 43 | `if found && si\|` | None + diagnostic (`&&` in P) | §3.1. |
| 44 | `@(build) \|` | CmdArg(unknown) → paths only | §3.4: the command is a runtime value; never evaluate it. |
| 45 | `ls -la \⏎ --colo\|`, `ls \|⏎ gr\|` | CmdArg(ls) / CmdName | §10 continuation. |
| 46 | `def f(): $ make && git pu\|` | CmdArg(git) | |
| 47 | `$?.\|` (P) | Py attr(Result) | §6.1. |
| 48 | `echo $?\|` | None | |
| 49 | `# x\|`, `echo a # b\|` | None | §10. |
| 50 | `cd ~/Doc\|`, `echo ~ro\|` | CmdArg → dirs / User → `~root` | §5.1. |
| 51 | `ls *.p\|` | None in the MVP (or explicit glob-expand action) | §5.3: globs are expanded at run time. Do not guess. |
| 52 | `echo {a,b\|` | CmdArg: paths on the current alternative (later) | §5.1. |
| 53 | `ls @\|`, `curl -d @da\|` | CmdArg (literal `@`) → provider (carapace knows `@file`) | §5.1 `@` literal except `@(`. |
| 54 | `@\|` at statement start | None (`@ `, `@name`, `@(` decided by the next char) | §2. |
| 55 | `@my_deco\|` | Py name | Decorator line. |
| 56 | `import o\|`, `from os import pa\|` | Py import → module names (pkgutil, no import) / static module attrs | |
| 57 | `$EDITOR = "vi\|`, `open("/us\|` | PyStrPath → paths, Python escaping | P strings. |
| 58 | `f = (x, y) => x.\|` | Py attr(base unknown) | §6.3; rewrite `=>` to `lambda` for jedi. |
| 59 | `ls \|> (it => it.sp\|` | Py attr(base unknown) | `it` is the lambda's parameter here (§6.2 free occurrences). |
| 60 | `x = 5 && \|` | None + diagnostic | §3.1: `&&` only in U-started lists. |
| 61 | `make & \|` (top level) / inside a block | CmdName / Py name | `&` ends the statement (§4.2), so the next statement's default applies. |
| 62 | `@ a & \|` | Py name | §7: `&` followed by an operand is bitwise and. |
| 63 | `echo @(f"{$(ls \|> .sp\|` | Py attr(str) | Requires an f-string-aware P lexer (see S2). |
| 64 | `d["k"] += \|` / `d["\|` at top level | Py / CmdArg (paths) | §2: before `+=` is typed, the first word is U (row 4). |

Nothing in this table needs runtime state or unbounded look-ahead. The candidate *sets* do depend on runtime data (PATH, namespace, cwd, env), as in any REPL. The *kinds* do not.

### 3.3 What the parser and tooling must provide

1. **One scanner shared by the compiler and completion.** It is the single source of truth for modes. This prevents xonsh's divergence between its completion grammar and its real parser.
2. A **resumable state** at each line start (a frame-stack snapshot) to allow incremental rescans of long buffers or files. Not needed for the REPL: a full rescan of ≤ 2 kB is < 1 ms in a Python char loop.
3. **Tolerance:** the scanner never raises. Errors become diagnostics; the cursor context is still produced.
4. The **current U command** as a list of words: raw text, static value when the word has no substitution, quote state. Env assigns are separated out.
5. For P: the **text span of the current P region** plus its enclosing value-pipe chain, so the shadow-Python rewrite (§4.4) can type `it` and `.attr`.
6. The **default mode** as an input.

**Hand-written scanner or tree-sitter.**

| | Hand-written pushdown scanner (Python) | tree-sitter |
|---|---|---|
| Context-sensitive rules (`\|$ ` vs `\|$X`, `?>` whitespace, header `:`, keyword at statement start, OPEN-1, block default by indentation, `@@`) | Straightforward | External scanner in C for most of them |
| P side (Python 3.12+ f-strings, xoxo extensions `\|>`, `=>`, `$X`, `?(`) | Python-string lexer only; parso or jedi do the rest | Fork of tree-sitter-python plus extensions |
| Behaviour on incomplete input | Exact: the frame stack *is* the answer | Generic error recovery; ERROR nodes can misplace the mode |
| Shared with the compiler | Yes | No (the compiler needs a Python AST anyway), so two grammars |
| Speed | ~1 µs/char; enough | Faster, incremental |
| IDE and highlighting | Feeds ptk highlighting directly | Editors (Neovim, Helix, Zed) for free |

**Recommendation:** a hand-written scanner now. Add a tree-sitter grammar later for editors only, checked against the same context table (§4.8), which acts as the conformance suite.

### 3.4 Recommended spec changes (none blocking)

| § | Current rule | Proposed change | Why | Blocking |
|---|---|---|---|---|
| §6 (line "P is Python (the version of the running interpreter)") | P lexing follows the running interpreter | Fix P **lexing** to one version-independent superset: PEP 701 f-strings (nested quotes), all string prefixes including `t`, and xoxo tokens inside f-string fields. Grammar features can still follow the interpreter. | Where `@(f"{x["k"]}")` ends differs between 3.11 and 3.12, so the mode of later text depends on the interpreter. That breaks rule 1, just as keywords would have (§2 already pins keywords for this reason). Alternative: require Python ≥ 3.12. | No |
| §1 "Text is U … after `\|`, `\|&` …" and §11 row 1 | Lists `\|` unconditionally | "after `\|`, `\|&` **in U**". In P, `\|` is bitwise or (§3.1, §7). | §1 and §3.1/§7 read as contradicting each other; a completion implementer could get row 32 wrong. | No |
| §2 `OPEN-1` | Silent on look-ahead | Add: "While the first word is being typed, it is a command; it becomes an assignment target when a standalone assignment operator follows." | Makes the one look-ahead rule explicit for completion and highlighting. | No |
| §11 | Six-row informal table | Make it normative: (a) the kind is computed by the §1 scan from the text before the cursor and the top-level default; (b) completion never executes user code (P2); (c) full position list = §3.2 of this note, kept as the test table. | Turns the promise into testable rules. Several positions are missing today: keywords at statement start, redirect targets, env-assign values, U and P strings, `${`, `~user`, `$?`, comments, `@(list)` commands. | No |
| §2 one-line blocks | Bodies after `header: ` default to P | Keep, but specify that the "statement without effect" hint suggests `$ `. Completion cannot help there without breaking P3. | Row 39 is the most likely surprise for shell users. | No |

---

## 4. Proposed architecture

```
keystroke ─▶ scanner (shared with compiler) ─▶ highlighting
Tab ───────▶ analyze(text, cursor, default) ─▶ Context (typed)
                                   │
                         route(Context.kind)  ── static table, no chain
                                   │
     ┌────────────┬──────────┬─────┴──────┬─────────────┬───────────┐
  commands     paths     env/users     python        external    nothing
  (PATH idx)  (scandir)  (Env)     static│jedi   carapace/fish/bash
                                   │
                    rank (fixed key) ─▶ insert/quote (xoxo rules) ─▶ ptk menu
     worker thread, generation counter; stale results dropped
```

### 4.1 Context model

```python
Context = (CmdName(prefix, quote, span, stmt_start: bool)
         | CmdArg(argv: tuple[Word], index, prefix, quote, span, env_assigns)
         | Redir(op, prefix, quote, span)
         | EnvAssignVal(name, prefix, quote, span)
         | EnvVar(prefix, braced, in_dq, span)
         | User(prefix, span)
         | Py(shadow: str, cursor: int, what: Name|Attr(base)|Import|Kwarg, span)
         | PyStrPath(prefix, quote, raw, span)
         | Nothing(reason))
Word = (raw: str, value: str | None)   # None when it contains $X, $(…), @(…)
```

`span` is the replacement range in the buffer. Everything after the cursor is left alone (insert mode).

### 4.2 Routing (replaces xonsh's chain)

| Kind | Providers (fixed) |
|---|---|
| CmdName | command index (PATH executables, aliases, xoxo builtins). At statement start, also the Python keywords. Duplicates collapse in the order that matches execution (alias > builtin > executable), with the kind shown as meta. |
| CmdArg | `route(cmd)`, resolved once per command name and cached: user override > xoxo builtin spec (`cd` → dirs) > xompletions module (compat adapter, later) > carapace (if in `carapace --list`) > fish (if it has a completion for it) > bash-completion file > paths. Alias names are resolved **only to choose the route**; the text is never rewritten. A route declares whether files are part of its answer, so paths are not blindly merged. If the route returns nothing, it shows its message (carapace `messages`). The path fallback applies only to commands with no route. |
| Redir, EnvAssignVal, PyStrPath | paths |
| EnvVar | env names (prefix), docs from xonsh `Env` as description |
| User | `pwd.getpwall()`, cached |
| Py | static path (§4.4); jedi for shapes the static path cannot type |
| Nothing | empty, with an optional reason in the status line |

Order of providers never matters, because each kind has one provider set. This alone removes most of xonsh's unpredictability and its wasted subprocesses (F7).

### 4.3 External providers

| Provider | Mechanism | Latency | Notes |
|---|---|---|---|
| carapace | `carapace <cmd> export <argv…> <prefix>`: structured JSON (`value`, `display`, `description`, `style`, `tag`, top-level `nospace`, `messages`), **unquoted** | 40–100 ms/Tab | Do not use the xonsh snippet (pre-quoted, `StopIteration`). Later: cache `carapace <cmd> export` (the static command tree: subcommands and flags with types, 438 kB for git) and answer subcommand and flag positions in-process in < 1 ms. Only dynamic positions (branches, hosts) then spawn. |
| fish | one persistent `fish --no-config -c 'while read -l l; complete -C "$l"; echo <sentinel>; end'` process; sync cwd and env deltas per request | 2–25 ms warm, 60 ms per spawn | Good second bridge with broad coverage. |
| bash | persistent bash with bash-completion sourced once; reuse the `compgen` driver logic from xonsh's `bash_completions` | to measure; startup is paid once | Third. xonsh pays the startup on every Tab. |
| man | option scraping, cached per man page | | last resort; later |

All of them run in the worker thread with a hard timeout and an explicit marker on timeout or failure (P4).

**Narrowing cache:** while the menu is open and the user types more characters of the same word (same argv and index, no separator `/ = , :` crossed), filter the cached list locally instead of asking the provider again. Valid for providers that declare prefix-filterable output (carapace and fish do for plain values).

### 4.4 Python completion: static first, jedi later

**Shadow Python.** Rewrite the current P region and its enclosing value-pipe chain into plain Python, following §12, with typed placeholders and a position map:

```
ls |> .splitlines() |> it[0].st|
⇒   _v1: str = __xoxo_str__                  # U stage before |> is str
    _v2 = _v1.splitlines()
    it = _v2
    it[0].st|
```

Other rewrites: `?>` gives `Result`; `$NAME` becomes `__xoxo_env__["NAME"]`, typed from the live env value's type; `$(…)` becomes `str`; `?(…)` and `$?` become `Result`; `x => e` becomes `lambda x: e`. xontrib-jedi already uses placeholder substitution, which shows that jedi copes with it.

**Static path (MVP), no execution:**
- Names: namespace keys ∪ builtins ∪ keywords ∪ names bound earlier in the buffer (parso: assignment and `for` targets, params, imports).
- Attributes: for a chain of plain names, walk with `inspect.getattr_static`; for placeholders (`str`, `Result`, `list[str]`), use their classes.
- Imports: module names via `pkgutil.iter_modules`, cached; attributes of already-imported modules only.
- Calls, subscripts and complex expressions are handed to jedi, or give no candidates in the MVP.

**jedi path (MVP+1):** `jedi.Interpreter(shadow, [namespace])` with `settings.allow_unsafe_interpreter_executions = False` (P2). Routing by expression *shape* (names → static, calls → jedi) is fixed. Never route by elapsed time: a time budget would make the result set depend on timing (P4).

**Insertion:** plain names only. No automatic `(` or `[`: that is xonsh's `os.pathsep[` bug. Signatures go in the meta column.

GIL caveat: jedi inference in a thread competes with the UI thread. Keep jedi on Tab only, never as-you-type. Warm it up when the prompt is idle. Watch free-threaded Python (3.13t+) as a later fix.

### 4.5 Ranking

- Candidate set: prefix matches (smart-case optional). Optional fuzzy tier, separate and after, marked.
- Key: `(tier, hidden, provider_rank, name_casefold, name)`. `hidden` means a leading `_` or `.` and is shown only when the prefix starts with it. `provider_rank` keeps the provider's own order when the provider declares it ordered (carapace tags, fish); otherwise it is 0.
- No history or frecency ranking by default. It can be an opt-in, separate key.
- The sort is total, so ties never fall back to set iteration order.

### 4.6 Speed: warm-up, caching, async

- **Startup:** import nothing for completion before the first prompt. After the prompt is idle, a background thread builds the PATH index, `carapace --list`, the pkgutil module list, starts the fish coprocess, then imports jedi and completes `os.` once.
- **Caches:** PATH index (invalidated on `$PATH` change or directory mtime); scandir per (dir, mtime) for large dirs; route per command; carapace static trees per command; the narrowing cache.
- **Async:** a ptk completer runs analysis and providers in a worker thread. Each request carries the buffer generation; stale results are discarded. Spinner after 100 ms.
- **As-you-type (optional):** in-process kinds only (CmdName, paths, EnvVar, Py static).

### 4.7 Insertion and quoting (U)

| User's quote state | Inserted form | Directory | Finished word |
|---|---|---|---|
| none, name has no specials | as is | `name/` | `name ` |
| none, name has whitespace or many specials | open `'…` | `'my dir/` (open) | `'my file' ` |
| none, name contains `'` | backslash-escape specials | `it\'s/` | `it\'s ` |
| `'` open | raw; `'` → `'\''` | stays open | `…' ` |
| `"` open | escape `\\ \" \$`, and `\@` before `(` | stays open | `…" ` |
| P string | Python escaping for that literal (raw or not) | | |

Backslash-escaped specials in U: whitespace, `' " \ $ ; & | < > ( )`, glob `* ? [`, braces `{ }`, `@(`, `~` and `#` at word start, and `=` in the first word (else it becomes an `env_assign`). Provider `nospace` suffixes are honoured. `${NAME` completes to `${NAME}`.

**Round-trip test:** for generated names (spaces, both quotes, `$`, `@(`, `*`, `{a,b}`, leading `~` or `#`, non-ASCII), insert the candidate into each quote context, then run the compiler's word expansion. It must yield exactly the name.

### 4.8 Testing context analysis

1. **Table**: `../../../tests/completion/contexts.py`, a list of `("text with | cursor", default, expected_context)`, seeded with §3.2 (64 rows) and grown with every bug. Expected values are compact constructors (`CmdArg("git", 1, prefix="ch")`).
2. **Oracle consistency:** for each example program in SPEC §14 and the test corpus, and each token boundary, the analyzer's mode equals the mode in the compiler's token stream. This is trivial while they share the scanner, and it becomes the conformance test for a future tree-sitter grammar.
3. **Prefix property:** `kind(analyze(t[:c], c)) == kind(analyze(t, c))` for random suffixes, excluding the declared `OPEN-1` case.
4. **Runtime independence (P1):** run the table under perturbed PATH, namespace, aliases and cwd.
5. **No-exec (P2):** namespace of trap objects.
6. **Ordering (P5):** shuffled provider outputs.
7. **Performance:** benchmarks for the analyzer at 100 B, 2 kB and 10 kB, and end-to-end with fake providers. CI thresholds at 3× the budgets.
8. A few **agent-tui** smoke scenarios (Tab menus in a real ptk session).

### 4.9 Scope

| MVP | Later |
|---|---|
| Shared scanner; `analyze`; the context table and properties 1–6 | tree-sitter grammar for editors (conformance via table 2) |
| CmdName (PATH index, aliases, builtins, keywords); paths; env vars; `~user` | jedi path (calls, chains, buffer-local inference) |
| Py static path (namespace, builtins, keywords, buffer names, `getattr_static`, placeholders `str`/`Result`, module names) | fish and bash persistent coprocesses; man scraping |
| carapace via `export` (subprocess, unquoted values) with route table and explicit messages | carapace static-tree cache; narrowing cache |
| xoxo quoting and insertion rules with round-trip tests | xompletions and xontrib compat adapter (xonsh `CompletionContext`) |
| Threaded completer, generation counter, timeouts with markers | as-you-type for in-process kinds; fuzzy tier; brace and glob completion; opt-in history ranking |

---

## Appendix: measurement scripts

The scratchpad scripts (`bench_xonsh.py`, `bench2.py` per-completer timings, `bench3.py` side-effect probe, `b4.py` chain trace, `prof.py` cProfile, `jb.py` jedi, `fishco.py` persistent fish) ran with `/home/jg/.local/xonsh-env/bin/python -I` and `setup(shell_type="none")`: no rc file, user config untouched. Numbers are from a single machine and are indicative.
