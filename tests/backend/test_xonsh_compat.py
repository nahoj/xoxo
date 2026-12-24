"""Every xonsh internal that XonshBackend relies on; fails loudly when one changes."""

import inspect
import os
import subprocess
import sys
import tempfile
from pathlib import Path
from types import SimpleNamespace

import pytest
from xonsh.procs import jobs as xonsh_jobs
from xonsh.procs import posix as xonsh_posix

from xoxo.runtime.types import Command
from xoxo.runtime.xonsh_backend import XonshBackend
from xoxo.runtime.xonsh_jobtable import install_locked_waitpid


def test_xonsh_version_range(xonsh_session: XonshBackend) -> None:
    import xonsh

    assert xonsh.__version__.startswith("0.25."), xonsh.__version__


def test_xonsh_still_defines_a_history_alias() -> None:
    """`XonshBackend` removes it; if xonsh drops it, notice."""
    from xonsh.aliases import make_default_aliases

    assert "history" in make_default_aliases()


def test_xonsh_still_defines_decorator_aliases() -> None:
    """XonshBackend removes them; a rename in xonsh would let some
    through, so this says what to look for."""
    from xonsh.aliases import make_default_aliases

    names = {str(name) for name in make_default_aliases() if str(name)[:1] == "@"}
    assert {"@thread", "@unthread", "@json", "@error_raise"} <= names


def test_run_subproc_signature(xonsh_session: XonshBackend) -> None:
    from xonsh.procs.specs import run_subproc

    params = list(inspect.signature(run_subproc).parameters)
    assert params[:3] == ["cmds", "captured", "envs"]


def test_command_pipeline_attributes(xonsh_session: XonshBackend) -> None:
    from xonsh.procs.specs import run_subproc

    pipeline = run_subproc(
        [["true"], "|", ["true"]], captured="hiddenobject", envs=[None] * 3
    )
    pipeline.end()
    assert pipeline.ended is True
    assert pipeline.proc is pipeline.procs[-1]
    assert pipeline.pipestatus == [0, 0]
    assert pipeline.returncode == 0
    assert [p.pid for p in pipeline.procs]


def test_session_attributes(xonsh_session: XonshBackend) -> None:
    from xonsh.built_ins import XSH
    from xonsh.dirstack import DIRSTACK
    from xonsh.main import _setup_controlling_terminal
    from xonsh.procs.jobs import ignore_sigtstp

    assert hasattr(XSH, "exit")
    assert isinstance(DIRSTACK, list)
    assert callable(_setup_controlling_terminal)
    assert callable(ignore_sigtstp)
    assert len(XSH.commands_cache.all_commands) > 0
    assert hasattr(XSH.env, "get_detyped")
    assert XSH.env["XONSH_SUBPROC_CMD_RAISE_ERROR"] is False
    assert XSH.env["XONSH_CAPTURE_ALWAYS"] is False


def test_uncaptured_last_command_writes_to_fd_1(xonsh_session: XonshBackend) -> None:
    """A hiddenobject pipeline inherits fd 1, so a dup2-swapped fd 1 receives it."""
    command = Command(("sh", "-c", "echo to-fd-1"))
    with tempfile.TemporaryFile() as target:
        saved = os.dup(1)
        try:
            os.dup2(target.fileno(), 1)
            xonsh_session.start([command], background=False).wait()
        finally:
            os.dup2(saved, 1)
            os.close(saved)
        target.seek(0)
        assert target.read() == b"to-fd-1\n"


def test_isolated_from_the_user_configuration(
    xonsh_session: XonshBackend, isolated_home: object
) -> None:
    for name in ("XONSH_CONFIG_DIR", "XONSH_DATA_DIR", "HOME"):
        assert str(isolated_home) in os.environ[name]


@pytest.mark.parametrize(
    "name", ["XONSH_SUBPROC_CMD_RAISE_ERROR", "XONSH_CAPTURE_ALWAYS"]
)
def test_pins(xonsh_session: XonshBackend, name: str) -> None:
    assert xonsh_session.env[name] is False


# Each redirect tuple form that XonshBackend sends, as run_subproc takes it:
# (argv with its redirects, where "F" is a file, starting content of F, F afterwards).
# `2>&1` and `1>&2` have no target: the first merges stderr into the file of stdout.
REDIRECT_FORMS = [
    (["cat", ("<", "F")], "in\n", None),  # stdout is the terminal; F is untouched
    (["sh", "-c", "echo o", (">", "F")], "old\n", "o\n"),
    (["sh", "-c", "echo o", (">>", "F")], "old\n", "old\no\n"),
    (["sh", "-c", "echo e >&2", ("2>", "F")], "old\n", "e\n"),
    (["sh", "-c", "echo e >&2", ("2>>", "F")], "old\n", "old\ne\n"),
    (["sh", "-c", "echo o; echo e >&2", (">", "F"), ("2>&1",)], "", "o\ne\n"),
]


@pytest.mark.parametrize(
    ("argv", "before", "after"),
    REDIRECT_FORMS,
    ids=[str(r[0][-1]) for r in REDIRECT_FORMS],
)
def test_redirect_tuple_forms(
    xonsh_session: XonshBackend,
    tmp_path: Path,
    capfd: pytest.CaptureFixture[str],
    argv: list[object],
    before: str,
    after: str | None,
) -> None:
    from xonsh.procs.specs import run_subproc

    target = tmp_path / "F"
    target.write_text(before)
    words = [
        tuple(str(target) if w == "F" else w for w in item)
        if isinstance(item, tuple)
        else item
        for item in argv
    ]
    pipeline = run_subproc([words], captured="hiddenobject", envs=[None])
    pipeline.end()
    assert pipeline.pipestatus == [0]
    assert target.read_text() == (before if after is None else after)
    assert capfd.readouterr().out == ("in\n" if after is None else "")


def test_stdout_to_stderr_tuple_form(
    xonsh_session: XonshBackend, capfd: pytest.CaptureFixture[str]
) -> None:
    from xonsh.procs.specs import run_subproc

    pipeline = run_subproc(
        [["echo", "o", ("1>&2",)]], captured="hiddenobject", envs=[None]
    )
    pipeline.end()
    captured = capfd.readouterr()
    assert (captured.out, captured.err) == ("", "o\n")


def test_unopenable_target_raises_xonsh_error(xonsh_session: XonshBackend) -> None:
    from xonsh.procs.specs import run_subproc
    from xonsh.tools import XonshError

    with pytest.raises(XonshError, match="/nonexistent/x"):
        run_subproc(
            [["true", (">", "/nonexistent/x")]], captured="hiddenobject", envs=[None]
        )


# What xonsh refuses at run time, which the parser refuses first:
# (commands as run_subproc takes them, message). Valid in bash, errors in xonsh; if
# xonsh ever accepts one, the test fails and the limit can be dropped from the docs.
REFUSED = [
    ([["echo", "o", ("1>&2",)], "|", ["cat"]], "Multiple redirections"),
    ([["echo", "o"], "|", ["cat", ("<", "/dev/null")]], "Multiple inputs for stdin"),
    ([["cat", ("<", "/dev/null"), ("<", "/dev/null")]], "Multiple inputs for stdin"),
    (
        [["true", ("2>", "/dev/null"), ("2>", "/dev/null")]],
        "Multiple redirections for stderr",
    ),
]


@pytest.mark.filterwarnings("ignore::ResourceWarning")  # xonsh's refusal path opens
# /dev/null and then refuses the command without closing it: xonsh's file, not xoxo's;
# the row is there to see xonsh refuse
@pytest.mark.parametrize(("commands", "message"), REFUSED)
def test_xonsh_refuses_what_the_parser_refuses(
    xonsh_session: XonshBackend, commands: list[object], message: str
) -> None:
    from xonsh.procs.specs import run_subproc
    from xonsh.tools import XonshError

    envs = [None] * len(commands)
    with pytest.raises(XonshError, match=message):
        run_subproc(commands, captured="hiddenobject", envs=envs)


def test_dup_orders_of_decision_28(xonsh_session: XonshBackend, tmp_path: Path) -> None:
    """`2> f 1>&2`: stdout joins the stderr that already goes to `f` in bash, but
    xonsh leaves the stdout line out of `f`; the order is as xonsh does it."""
    from xonsh.procs.specs import run_subproc

    target = tmp_path / "f"
    run_subproc(
        [["sh", "-c", "echo o; echo e >&2", ("2>", str(target)), ("1>&2",)]],
        captured="hiddenobject",
        envs=[None],
    ).end()
    assert target.read_text() == "e\n"


def test_the_not_found_check_uses_the_function_xonsh_launches_with() -> None:
    """`XonshBackend` asks `locate_executable` whether a command exists,
    which is what xonsh's `resolve_binary_loc` asks; the two must stay one function."""
    from xonsh.procs import executables, specs

    from xoxo.runtime import xonsh_backend

    assert specs.locate_executable is executables.locate_executable
    assert xonsh_backend.locate_executable is executables.locate_executable
    assert "locate_executable(cmd0)" in inspect.getsource(
        specs.SubprocSpec.resolve_binary_loc
    )


def test_xonsh_prints_no_traceback_hint_when_the_variable_is_set(
    xonsh_session: XonshBackend,
) -> None:
    from xonsh.built_ins import XSH

    assert XSH.env["XONSH_SHOW_TRACEBACK"] is False
    assert XSH.env["SUGGEST_COMMANDS"] is False


# --- the job table that `jobs`, `fg` and `bg` read ---------------------


def test_the_job_functions_xoxo_replaces_still_have_the_shape_it_relies_on() -> None:
    from xonsh.procs import jobs

    parameters = list(inspect.signature(jobs.resume_job).parameters)
    assert parameters == ["args", "wording"]
    assert jobs.fg.__xonsh_threadable__ is False
    assert callable(jobs.get_jobs) and callable(jobs.get_tasks)
    assert callable(jobs._continue) and callable(jobs.use_main_jobs)


def test_a_job_has_the_keys_and_statuses_xoxo_reads(
    xonsh_session: XonshBackend,
) -> None:
    """`cmds` holds lists of words and "|" and ends with "&" for a background job;
    `status` starts as "running"; `obj` has `poll`; the stop writes "stopped"."""
    from xonsh.procs import jobs

    proc = xonsh_session.start(
        [Command(("sleep", "5")), Command(("cat",))], background=True
    )
    try:
        assert proc.job_number is not None
        job = jobs.get_jobs()[proc.job_number]
        assert job["cmds"] == [["sleep", "5"], "|", ["cat"], "&"]
        assert (job["status"], job["bg"]) == ("running", True)
        assert job["obj"].poll() is None
    finally:
        for pid in proc.pids:
            os.kill(pid, 9)
        proc.wait()
    assert '"stopped"' in inspect.getsource(jobs.proc_untraced_waitpid)


def test_xonshs_cd_returns_the_triple_and_has_no_threading_attribute() -> None:
    """The wrapper in `XonshBackend` relies on both."""
    from xonsh import dirstack

    assert not hasattr(dirstack.cd, "__xonsh_threadable__")
    assert list(inspect.signature(dirstack.cd).parameters) == ["args", "stdin"]
    assert dirstack.cd(["/"]) == (None, None, 0)
    os.chdir(dirstack.XSH.env["OLDPWD"])


def test_the_builtins_xonsh_links_are_known() -> None:
    """Completion leaves out the names `XSH.load` adds to `builtins` (except `aliases`); an xonsh upgrade that adds one shows here. A fresh process: in this
    one xonsh may be loaded already, and the diff around `XSH.load` empty."""
    code = (
        "from xoxo.runtime.xonsh_backend import XonshBackend\n"
        "print(*sorted(XonshBackend({'__name__': '__main__'}).runtime_builtins()))"
    )
    done = subprocess.run(
        [sys.executable, "-c", code], capture_output=True, text=True, check=True
    )
    assert done.stdout.split() == sorted(
        [
            "XonshCalledProcessError",
            "XonshError",
            "__xonsh__",
            "default_aliases",
            "events",
            "print_color",
            "printx",
        ]
    )


def test_proc_untraced_waitpid_signature_and_lock(xonsh_session: XonshBackend) -> None:
    """T12.0a: the wrapper installed by `XonshBackend` mirrors xonsh's function."""
    from xonsh.procs import jobs

    params = list(inspect.signature(jobs.proc_untraced_waitpid).parameters)
    assert params == ["proc", "hang", "task", "raise_child_process_error"]
    with subprocess.Popen(["true"]) as proc:  # `with` waits for it
        assert hasattr(proc, "_waitpid_lock")


def test_proc_proxy_reports_through_the_names_xoxo_patches(
    xonsh_session: XonshBackend,
) -> None:
    """T29.5: `install_alias_errors` replaces `proxies.get_proc_proxy_name` and
    `xonsh.tools.print_exception`: `ProcProxy` must still call both by those names
    (the latter through the module), with a `source_msg` of `Exception in …`."""
    from xonsh.procs import proxies

    for cls in (proxies.ProcProxy, proxies.ProcProxyThread):
        source = inspect.getsource(cls)
        assert "xt.print_exception(" in source
        assert "get_proc_proxy_name(self)" in source
    assert 'source_msg="Exception in "' in inspect.getsource(proxies.ProcProxy)
    assert getattr(proxies.get_proc_proxy_name, "xoxo_wrapped", False)


def test_stages_threads_share_sys_stdout_whatever_the_order_they_end(
    xonsh_session: XonshBackend,
) -> None:
    """R3: `ProcProxyThread.run` enters `xt.redirect_stdout(STDOUT_DISPATCHER)` in
    each thread (by that name, through the module). A thread that ends while another
    still runs must not put the process's stream back under it."""
    import sys

    import xonsh.tools as xt
    from xonsh.procs import proxies

    assert "xt.redirect_stdout(STDOUT_DISPATCHER)" in inspect.getsource(
        proxies.ProcProxyThread
    )
    assert "xt.redirect_stderr(STDERR_DISPATCHER)" in inspect.getsource(
        proxies.ProcProxyThread
    )
    for stream, enter in (
        ("stdout", xt.redirect_stdout),
        ("stderr", xt.redirect_stderr),
    ):
        dispatcher = getattr(proxies, f"{stream.upper()}_DISPATCHER")
        before = getattr(sys, stream)
        first, second = enter(dispatcher), enter(dispatcher)
        with first:
            with second:
                pass
            assert getattr(sys, stream) is dispatcher  # `second` ended, `first` runs
        assert getattr(sys, stream) is before
        first, second = enter(dispatcher), enter(dispatcher)
        with first:
            second.__enter__()
        assert getattr(sys, stream) is dispatcher  # `first` ended, `second` runs
        second.__exit__(None, None, None)
        assert getattr(sys, stream) is before


def test_a_stage_thread_never_closes_the_processs_own_streams(
    xonsh_session: XonshBackend, monkeypatch: pytest.MonkeyPatch
) -> None:
    """T49: `ProcProxyThread.run`'s own guard (`handle is sys.stderr`) misses the
    process's stream while the dispatcher is `sys.stderr`, and the dispatcher once it
    is not (`aliases.xo`, `a | b | cat`). A stand-in plays the process's stream, so a
    failure closes only it."""
    import io

    from xonsh.procs import proxies

    assert "safe_fdclose(sp_stderr)" in inspect.getsource(proxies.ProcProxyThread)
    for stream in ("stdout", "stderr"):
        dispatcher = getattr(proxies, f"{stream.upper()}_DISPATCHER")
        monkeypatch.setattr(dispatcher, "default", io.StringIO())
        monkeypatch.setattr(sys, stream, dispatcher)  # a stage is running
        proxies.safe_fdclose(dispatcher.default)
        monkeypatch.setattr(sys, stream, sys.__stdout__)  # no stage is running
        proxies.safe_fdclose(dispatcher)  # its `close` closes its default
        assert not dispatcher.default.closed


def test_prev_proc_closer_still_polls() -> None:
    from xonsh.procs.pipelines import PrevProcCloser

    assert "proc.poll()" in inspect.getsource(PrevProcCloser.run)


def test_what_xoxo_wraps_to_close_the_shells_end_of_a_pipe() -> None:
    """``xonsh_backend._install_closed_pipes``: ``SubprocSpec.run`` starts one stage,
    whose ``pipe_channels`` are its pipe to the next one; closing a write end twice,
    as xonsh does after xoxo, is harmless."""
    from xonsh.procs.pipes import PipeChannel
    from xonsh.procs.specs import SubprocSpec

    # the wrapper or xonsh's own: whether a backend was made before
    assert "pipeline_group" in inspect.signature(SubprocSpec.run).parameters
    source = inspect.getsource(SubprocSpec)
    assert "self.pipe_channels = []" in source
    assert "self.is_proxy = True" in source
    channel = PipeChannel.from_pipe()
    channel.close_writer()
    channel.close_writer()
    assert os.read(channel.read_fd, 1) == b""
    channel.close()


def test_what_xoxo_wraps_to_keep_the_suspend_key() -> None:
    """``install_suspend_key``: a ``PopenThread`` disables the key and restores it
    itself; ``CommandPipeline._return_terminal`` then puts back the saved terminal
    state. If xonsh stops doing that, remove the wrapper."""
    from xonsh.procs.pipelines import CommandPipeline

    original = inspect.unwrap(CommandPipeline._return_terminal)
    assert "self._term_state" in inspect.getsource(original)
    popen = xonsh_posix.PopenThread
    assert "self._disable_suspend_keybind()" in inspect.getsource(popen.__init__)
    assert callable(popen._restore_suspend_keybind)


def test_a_pipeline_goes_through_the_waitpid_wrapper(
    xonsh_session: XonshBackend, monkeypatch: pytest.MonkeyPatch
) -> None:
    from xonsh.procs import jobs

    installed = jobs.proc_untraced_waitpid
    calls: list[object] = []

    def spy(*args: object, **kwargs: object) -> object:
        calls.append(args[0])
        return installed(*args, **kwargs)  # type: ignore[arg-type]

    monkeypatch.setattr(jobs, "proc_untraced_waitpid", spy)
    # Commands that outlive the start: with `true`, a loaded machine lets both exit
    # before xonsh looks at them, it never calls waitpid, and the spy sees nothing.
    cmds = [Command(("sleep", "0.3")), Command(("sleep", "0.3"))]
    assert xonsh_session.start(cmds, background=False).wait() == (0, 0)
    assert calls


def test_what_xoxo_wraps_to_reach_the_stages_on_ctrl_c(
    xonsh_session: XonshBackend,
) -> None:
    """T55 (``xonsh_jobtable.ThreadProcs``): the SIGINT handler of a stage's thread is
    the method ``_signal_int``, taken when the thread is made; the loop that waits for
    a pipeline calls ``_prev_procs_done`` at each turn; the pipeline has the group it
    gave the terminal to, and calls ``_close_prev_procs`` on itself. R1
    (``restore_sigint``, ``ctrl_c_left_the_line_open``): the thread puts back
    ``old_int_handler``, the handler marks ``_interrupted``, and the waitpid that
    prints a newline for a death by signal sets ``signal``."""
    from xonsh.procs import jobs as xonsh_jobs
    from xonsh.procs.pipelines import CommandPipeline
    from xonsh.procs.proxies import ProcProxyThread

    made = inspect.getsource(ProcProxyThread.__init__)
    assert "signal.signal(signal.SIGINT, self._signal_int)" in made
    assert "self.old_int_handler = signal.signal(" in made
    assert "self._interrupted = False" in made
    assert "proc.signal = (os.WTERMSIG(wcode)" in inspect.getsource(
        xonsh_jobs.proc_untraced_waitpid.__wrapped__  # type: ignore[attr-defined]
    )
    assert "self._prev_procs_done()" in inspect.getsource(CommandPipeline.iterraw)
    assert "self.term_pgid = pipeline_group" in inspect.getsource(
        CommandPipeline.__init__
    )
    assert "self._close_prev_procs()" in inspect.getsource(CommandPipeline)
    assert ProcProxyThread._signal_int.__wrapped__  # type: ignore[attr-defined]
    assert CommandPipeline._prev_procs_done.__wrapped__  # type: ignore[attr-defined]


# --- the alias table  (T21.3) ----------------------------------------


def test_xsh_load_keeps_the_table_it_is_given(xonsh_session: XonshBackend) -> None:
    from xonsh.built_ins import XSH

    from xoxo.runtime.xonsh_aliases import XoxoAliases

    assert isinstance(XSH.aliases, XoxoAliases)
    assert XSH.aliases is xonsh_session._aliases
    import builtins

    assert builtins.aliases is XSH.aliases  # type: ignore[attr-defined]


def test_aliases_keep_their_entries_in_raw_and_docs_only() -> None:
    """``XoxoAliases`` makes both properties, so that a subshell's copy of the two is
    a copy of the table."""
    from xonsh.aliases import Aliases

    table = Aliases({"a": {"alias": ["ls"], "doc": "d"}})
    assert vars(table) == {"_raw": {"a": ["ls"]}, "_docs": {"a": "d"}}


def test_xonsh_sources_a_file_in_ctx(xonsh_session: XonshBackend) -> None:
    """``xonsh_env`` makes `XSH.ctx` a property, for a subshell's `source-xonsh`."""
    from xonsh.aliases import source_alias_fn
    from xonsh.built_ins import XSH, XonshSession

    assert "ctx = XSH.ctx" in inspect.getsource(source_alias_fn)
    assert isinstance(vars(XonshSession)["ctx"], property)  # ours: xonsh has none
    assert "ctx" in vars(XSH)


def test_the_default_table_holds_no_string() -> None:
    """`XoxoAliases.__setitem__` runs for these inside `XSH.load`, before the compile
    hook exists: a `str` there would be refused."""
    from xonsh.aliases import make_default_aliases

    strings = [k for k, v in make_default_aliases().items() if isinstance(v, str)]
    assert strings == []


def test_resolve_alias_asks_the_table_with_a_list_and_decorators() -> None:
    """`XoxoAliases.get` answers None for an `Unaliased` name: xonsh must call it with
    the command list and the `decorators` keyword."""
    from xonsh.procs.specs import SubprocSpec

    source = inspect.getsource(SubprocSpec.resolve_alias)
    assert "XSH.aliases.get(" in source
    assert "self.cmd," in source and "decorators=decorators" in source


def test_a_str_subclass_reaches_resolve_alias_unchanged(
    xonsh_session: XonshBackend,
) -> None:
    from xonsh.built_ins import XSH
    from xonsh.procs.specs import run_subproc

    from xoxo.runtime.aliases import Unaliased

    seen: list[object] = []
    real = XSH.aliases.get

    def spy(key: object, default: object = None, decorators: object = None) -> object:
        seen.append(key[0] if isinstance(key, list) else key)  # type: ignore[index]
        return real(key, default, decorators)

    XSH.aliases.get = spy  # type: ignore[method-assign]
    try:
        pipeline = run_subproc(
            [[Unaliased("true")]], captured="hiddenobject", envs=[None]
        )
        pipeline.end()
    finally:
        del XSH.aliases.get
    assert seen
    assert all(isinstance(name, Unaliased) for name in seen)


def test_func_alias_keeps_its_function() -> None:
    from xonsh.aliases import FuncAlias

    def f(args: list[str]) -> None: ...

    assert FuncAlias("f", f).func is f


def test_proxy_helpers_xoxo_will_call_exist() -> None:
    from xonsh import aliases
    from xonsh.procs import proxies

    assert callable(proxies.parse_proxy_return)
    assert callable(aliases.run_alias_by_params)


def test_run_alias_by_params_fills_the_parameters_a_function_names() -> None:
    from xonsh.aliases import run_alias_by_params

    def f(stderr, args):  # type: ignore[no-untyped-def]
        return (args, stderr)

    assert run_alias_by_params(f, {"args": ["a"], "stderr": "E", "stdin": None}) == (
        ["a"],
        "E",
    )


@pytest.mark.parametrize(
    ("returned", "out", "err", "status"),
    [
        (None, "", "", 0),
        (3, "", "", 3),
        ("o\n", "o\n", "", 0),
        (("o", "e"), "o", "e\n", 0),
        (("o", "e", 4), "o", "e\n", 4),
        ((None, "e\n", 2), "", "e\n", 2),
    ],
)
def test_parse_proxy_return_reads_the_forms_a_function_alias_returns(
    returned: object, out: str, err: str, status: int
) -> None:
    import io

    from xonsh.procs.proxies import parse_proxy_return

    o, e = io.StringIO(), io.StringIO()
    assert parse_proxy_return(returned, o, e) == status
    assert (o.getvalue(), e.getvalue()) == (out, err)


def test_xonsh_gives_a_function_alias_no_stdin_alone_and_a_file_redirected(
    xonsh_session: XonshBackend, tmp_path: Path
) -> None:
    """What `FunctionAlias.call` imitates when xoxo runs the function itself."""
    from xonsh.built_ins import XSH

    from xoxo.runtime.types import Redirect

    seen: list[object] = []

    def probe(args, stdin):  # type: ignore[no-untyped-def]
        seen.append(stdin)

    XSH.aliases["xoxo_probe"] = probe
    try:
        xonsh_session.start([Command(("xoxo_probe",))], background=False).wait()
        source = tmp_path / "in"
        source.write_text("x")
        redirected = Command(("xoxo_probe",), (Redirect(0, "r", str(source)),))
        xonsh_session.start([redirected], background=False).wait()
    finally:
        del XSH.aliases["xoxo_probe"]
    assert seen[0] is None
    assert hasattr(seen[1], "read")


def test_xonsh_which_joins_a_non_callable_alias_entry() -> None:
    """`TextAlias.__iter__` relies on it: `which` prints `" ".join(entry)`."""
    from xonsh.xoreutils import which

    assert '" ".join(alias)' in inspect.getsource(which.print_alias)


# --- the variable patterns  (T25.2, decision 151) ---------------------


def test_xonshs_find_var_pattern_is_the_one_xoxo_replaces() -> None:
    """`xonsh_env` answers like this method with a cache; if its source, or the
    methods that store into the environment's dict, or the writers of `Env._vars`
    change, read decision 151 and the new xonsh code before updating the hash."""
    import hashlib

    from xonsh.environ import Env, InternalEnvironDict

    import xoxo.runtime.xonsh_env  # noqa: F401  (the patch)

    source = inspect.getsource(Env._xonsh_find_var_pattern)  # type: ignore[attr-defined]
    assert hashlib.sha256(source.encode()).hexdigest()[:16] == "573feeec39ded749"
    own = {
        name
        for name, value in vars(InternalEnvironDict).items()
        if callable(value) or isinstance(value, property)
    }
    assert own == {
        "__delitem__",
        "__init__",
        "__ior__",
        "__iter__",  # xoxo's: ChainMap's would read the value of every session global
        "__len__",  # xoxo's too
        "__setitem__",
        "_local",
        "del_locally",
        "get_local_overrides",
        "maps",
        "pop",
        "popitem",
        "set_local_overrides",
        "set_locally",
    }
    env_source = inspect.getsource(inspect.getmodule(Env))  # type: ignore[arg-type]
    import re

    writers = re.findall(
        r"self\._vars(?:\[[^\]]*\]\s*=[^=]|\.(?:pop|update|clear))", env_source
    )
    assert len(writers) == 3, (
        writers
    )  # __init__ (the "__THREAD_LOCAL__" key), register, deregister
    # The whole class (a changed signature, a new writer) and the direct users of its
    # maps outside it: Env reads `_d._local` once, and none writes.
    class_source = inspect.getsource(InternalEnvironDict)
    assert hashlib.sha256(class_source.encode()).hexdigest()[:16] == "3fa5acdbc739274a"
    direct = re.findall(r"_d\._(?:local|global)\b", env_source)
    assert len(direct) == 1, direct


@pytest.mark.parametrize(
    ("name", "digest"),
    [("_xonsh_detype", "d15f314a8caeabdf"), ("_xonsh_swap", "a544d61241e528a8")],
)
def test_the_env_methods_xoxo_replaces_are_unchanged(name: str, digest: str) -> None:
    """`xonsh_env` rewrites `Env.detype` and wraps `Env.swap`, which pins to the thread
    what it restores; if either changes, read the new code before updating the hash.
    The dict's class is pinned by the test above."""
    import hashlib

    from xonsh.environ import Env

    import xoxo.runtime.xonsh_env  # noqa: F401  (the patch)

    source = inspect.getsource(getattr(Env, name))
    assert hashlib.sha256(source.encode()).hexdigest()[:16] == digest


def test_expand_path_is_what_xonshs_p_strings_expand(
    xonsh_session: XonshBackend, monkeypatch: pytest.MonkeyPatch
) -> None:
    """`p"…"` is `Path(backend.expand_path(text))` (T25.3): `docs/strings.rst`'s table
    (`$EVAR`), `${NAME}` left as typed, an unset name left as typed, `~` at the start
    and after the first `=` and each `:` after it. A xonsh upgrade that changes
    `expand_path` shows here."""
    env = xonsh_session.env
    monkeypatch.setitem(env, "EVAR", "1")
    monkeypatch.setenv("HOME", "/home/x")  # `~` is expanded by `os.path`
    monkeypatch.delitem(env, "XOXO_NOT_SET", raising=False)
    expand = xonsh_session.expand_path
    assert expand("/$EVAR/'{var}'") == "/1/'{var}'"
    assert expand("/$EVAR/\\'{var}\\'") == "/1/\\'{var}\\'"
    assert expand("${EVAR}/a") == "${EVAR}/a"
    assert expand("$XOXO_NOT_SET/a") == "$XOXO_NOT_SET/a"
    assert expand("~/x") == "/home/x/x"
    assert expand("a=~/x:~/y") == "a=/home/x/x:/home/x/y"
    assert expand("a/~") == "a/~"
    monkeypatch.setitem(env, "EXPAND_ENV_VARS", False)
    assert expand("/$EVAR/a") == "/$EVAR/a"
    assert expand("~/x") == "/home/x/x"
    monkeypatch.setitem(env, "EXPAND_ENV_VARS", True)
    monkeypatch.setitem(env, "XONSH_SUBPROC_ARG_EXPANDUSER", False)
    assert expand("~/$EVAR") == "~/1"


class _RecordingLock:
    def __init__(self, free: bool) -> None:
        self.free = free
        self.calls: list[tuple[str, bool]] = []

    def acquire(self, blocking: bool = True) -> bool:
        self.calls.append(("acquire", blocking))
        return self.free

    def release(self) -> None:
        self.calls.append(("release", True))


@pytest.mark.parametrize(
    ("hang", "free", "calls"),
    [
        (True, True, [("acquire", True), ("release", True)]),
        (False, True, [("acquire", False), ("release", True)]),
        (False, False, [("acquire", False)]),
    ],
)
def test_waitpid_takes_the_lock_of_a_popen_thread(
    hang: bool, free: bool, calls: list[tuple[str, bool]]
) -> None:
    """T72.10 (``install_locked_waitpid``): a ``PopenThread`` is a wrapper around the
    ``Popen`` whose lock guards the waitpid, and ``procs.posix`` has its own name."""
    install_locked_waitpid()
    wrapped = xonsh_jobs.proc_untraced_waitpid
    assert getattr(wrapped, "xoxo_wrapped", False)
    assert xonsh_posix.proc_untraced_waitpid is wrapped

    lock = _RecordingLock(free)
    # No pid: xonsh's function returns at once.
    popen = SimpleNamespace(pid=None, _waitpid_lock=lock)
    wrapped(SimpleNamespace(pid=None, proc=popen), hang=hang)
    assert lock.calls == calls


def test_the_directory_builtins_read_the_modules_stack(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """``own_dirstack`` puts a thread's list in the place of `DIRSTACK`."""
    from xonsh import dirstack

    monkeypatch.setattr(dirstack, "DIRSTACK", ["/elsewhere"])
    monkeypatch.setitem(dirstack.XSH.env, "PWD", "/here")
    assert dirstack.dirs_fn(long=True) == ("/here /elsewhere\n", None, 0)
    # what xoxo wraps to give the stack back while the `on_chdir` handlers run
    change = inspect.unwrap(dirstack._change_working_directory)
    assert "on_chdir.fire(" in inspect.getsource(change)
    for builtin in (dirstack.cd, dirstack.pushd_fn, dirstack.popd_fn):
        assert "_change_working_directory(" in inspect.getsource(builtin)


def test_the_tracer_prints_through_a_keyword_default() -> None:
    """``XonshBackend.trace`` replaces it, to send the trace of a file to stderr."""
    from xonsh.tracer import TracerType

    assert TracerType.trace.__kwdefaults__ is not None
    assert "print_color" in TracerType.trace.__kwdefaults__
