---
name: xoxo-review
description: "Notes for reviewing an xoxo task or milestone (what earlier reviews caught). Draft: notes only, not a process."
---

DRAFT, deliberately incomplete. See also xoxo-testing and xoxo-hands-on.

- Check the exit criteria against their own examples; say "not met" when the example was swapped for an easier case (M11).
- Do not accept "no flaky test" from a single re-run: look for the measurement (M11, M13). The measurement is the suspect row in a loop under load, not N full runs on a quiet machine; do not write "ten runs in a row" as an exit criterion (M19).
- Do not accept evidence that cannot fail (an untouched mtime, a state the process already has).
- A warning or number seen once beside the task is a finding: trace it in the same session (M14).
- Numbers in a task text (columns, counts) may be wrong: compare with the program (M12).
- Run the suite on both Python versions at a milestone's end, `-m perf` on 3.14, seeds 1–6 after a scanner change, and look for a warnings summary.
- Try the shell by hand for a few minutes: reviews found defects that way every time.
- Fix small things in the review itself, record the rest as the next milestone's first tasks (T<n>.0a, b, …), one concern each.
