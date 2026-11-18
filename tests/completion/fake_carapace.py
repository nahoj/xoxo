#!/usr/bin/env python3
"""A stand-in for `carapace`, driven by the command it is asked about.

    fake_carapace.py --list
    fake_carapace.py CMD export CMD ARGV…

Commands: ``fast`` answers after 10 ms, ``slow`` after 3 s (it writes its pid to
``$FAKE_CARAPACE_PID`` first), ``badjson`` and ``crash`` fail, ``messages`` has only
messages, ``nospace`` has values and a ``nospace`` set, ``opt`` answers whole
`--opt=value` words as carapace does, ``argv`` returns the argv it received as values,
``empty`` has nothing to say, ``env`` answers the value of ``$FAKE_CARAPACE_VAR``,
``stdin`` reads its stdin and answers what it got (``eof`` when it ended at once).
"""

import json
import os
import sys
import time

COMMANDS = [
    "fast",
    "slow",
    "badjson",
    "crash",
    "messages",
    "nospace",
    "opt",
    "argv",
    "empty",
    "env",
    "stdin",
    "files",
    "mixed",
]


def reply(
    values: list[dict[str, str]],
    *,
    messages: list[str] | None = None,
    nospace: str = "",
) -> None:
    document = {
        "version": "v0",
        "messages": messages or [],
        "nospace": nospace,
        "values": values,
    }
    print(json.dumps(document))


def main(argv: list[str]) -> None:
    if argv == ["--list"]:
        print(
            json.dumps({name: [{"name": name, "group": "common"}] for name in COMMANDS})
        )
        return
    command, export, _same, *words = argv
    assert export == "export", argv
    prefix = words[-1] if words else ""
    if command == "fast":
        time.sleep(0.01)
        reply(
            [
                {"value": "alpha", "display": "alpha", "description": "first"},
                {"value": "beta", "display": "beta"},
            ]
        )
    elif command == "slow":
        with open(os.environ["FAKE_CARAPACE_PID"], "w") as pid_file:
            pid_file.write(str(os.getpid()))
        time.sleep(3)
        reply([{"value": "late"}])
    elif command == "badjson":
        print("{not json")
    elif command == "crash":
        print("boom", file=sys.stderr)
        sys.exit(2)
    elif command == "messages":
        reply([], messages=["no repository here", "second line"])
    elif command == "nospace":
        reply([{"value": "dir/"}, {"value": "key="}, {"value": "word"}], nospace="/=")
    elif command == "opt":
        name, _, _value = prefix.partition("=")
        reply(
            [
                {"value": f"{name}={v}", "display": v}
                for v in ("always", "auto", "never")
            ]
        )
    elif command == "files":  # in codepoint order, as carapace lists a directory
        names = ["B", "_x", ".h", "a", "c"]
        reply([{"value": n, "tag": "files"} for n in names])
    elif command == "mixed":
        tags = [("z", "commands"), ("b", "files"), ("A", "files"), ("a", "commands")]
        reply([{"value": n, "tag": t} for n, t in tags])
    elif command == "env":
        reply([{"value": os.environ.get("FAKE_CARAPACE_VAR", "unset")}])
    elif command == "stdin":
        reply([{"value": sys.stdin.read() or "eof"}])
    elif command == "argv":
        reply([{"value": word} for word in words])
    else:
        reply([])


if __name__ == "__main__":
    main(sys.argv[1:])
