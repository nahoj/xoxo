réécrire pour attendre la fin de chaque commande ?
move the clone to the wsl home too on the runner?


______ test_a_history_file_that_vanishes_warns_once_and_the_shell_goes_on ______
[gw0] linux -- Python 3.14.10 /root/.venv/bin/python
repl = (<xoxo.repl.loop.Repl object at 0x7ead41b95550>, <prompt_toolkit.input.posix_pipe.PosixPipeInput object at 0x7ead4259f650>)
isolated_history = PosixPath('/tmp/pytest-of-root/pytest-0/popen-gw0/test_a_history_file_that_vanis0/state/history')
capfd = <_pytest.capture.CaptureFixture object at 0x7ead42953cd0>
def test_a_history_file_that_vanishes_warns_once_and_the_shell_goes_on(
repl: tuple[Repl, Any],
isolated_history: Path,
capfd: pytest.CaptureFixture[str],
) -> None:
import shutil

        shell, pipe = repl
        pipe.send_text(f"echo one{ENTER}")
        send_later(
            pipe,
            f"echo two{ENTER}",
            f"echo three{ENTER}",
            UP,
            f"{ENTER}{CTRL_D}",
            delay=0.6,
        )
        # remove the directory after the first input was stored
        threading.Timer(0.3, shutil.rmtree, [isolated_history.parent]).start()
        shell.run()
        captured = capfd.readouterr()
>       assert captured.out == "one\ntwo\nthree\nthree\n"  # Up recalls the last
        ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
E       AssertionError: assert 'one\ntwo\nthree\n' == 'one\ntwo\nthree\nthree\n'
E
E           one
E           two
E           three
E         - three
tests/e2e/test_repl.py:843: AssertionError
=========================== short test summary info ============================
FAILED tests/e2e/test_repl.py::test_a_history_file_that_vanishes_warns_once_and_the_shell_goes_on
====== 1 failed, 6967 passed, 8 skipped, 3 xfailed in 1396.64s (0:23:16) =======
