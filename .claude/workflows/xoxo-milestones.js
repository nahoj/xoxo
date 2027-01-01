export const meta = {
  name: 'xoxo-milestones',
  description: 'xoxo: take a list of tasks (a milestone, a few loose tasks, or a request in words) to done: plan if needed, implement in Sonnet sessions, review with Opus, fix, check, close',
  whenToUse: 'Unattended xoxo runs on project/TASKS.md; resumes from TASKS.md, STATUS.md and git. To change the plan of a running run, write to project/INBOX.md',
  phases: [
    { title: 'Intake', detail: 'Opus folds project/INBOX.md into the plan, when the manager wrote there', model: 'sonnet' }, // was Opus
    { title: 'Plan', detail: 'Sonnet reads TASKS/STATUS/git: what comes next', model: 'sonnet' },
    { title: 'Design', detail: 'Opus designs what the goal needs, then writes its tasks', model: 'sonnet' }, // was Opus
    { title: 'Implement', detail: 'Sonnet, 1-4 tasks per session, one commit per task', model: 'sonnet' },
    { title: 'Arbitrate', detail: 'Opus settles a gap an implementer reports', model: 'opus' },
    { title: 'Review', detail: 'Opus reviews a unit; fixes written in TASKS.md', model: 'opus' },
    { title: 'Fix', detail: 'Sonnet does the review fixes', model: 'sonnet' },
    { title: 'Check', detail: 'Opus checks the fixes, then closes the unit', model: 'opus' },
    { title: 'Hygiene', detail: 'tree state, stray processes, agent-tui sessions, real home', model: 'haiku' },
  ],
}

// ---------------------------------------------------------------------------
// Everything the PO wrote in TASKS.md is to be done. What is not a task yet (notes, a
// "To plan" section, a rough bullet) is planned by the run itself ("design") and then
// implemented and reviewed like the rest; the manager does not write those tasks.
//
// A run takes work to done, unit by unit. A *unit* is what one review covers: about
// five tasks, at the planner's judgement: a part of a milestone, a small milestone, or
// a few loose tasks, without mixing repos or unrelated concerns. For each unit:
//   [design] -> implement (sessions) -> review -> fix -> check -> ... -> closed
// "Closed" means: tasks done, reviewed, review fixes done and checked, task texts
// deleted from TASKS.md (AGENTS.md). Review fixes are not left for later work: a
// finding is fixed in the unit, or deliberately moved (the backlog, a PO question) with
// its reason.
//
// State lives in the repo (TASKS.md ticks and "Review fixes" lists, STATUS.md,
// commit subjects), never in this script, so a run can be resumed (resumeFromRunId)
// or restarted from scratch.
//
// Agents may stop early with a reason: the planner when the goal is reached or what
// remains is not worth doing now; an implementer when a task turns out wrong or
// pointless; a reviewer or checker when the unit should not go on. The run also
// stops on a quota (agent unavailable), after args.maxReviews reviews, or when the
// token budget runs low.
//
// The manager (the session that launched the run) changes the plan without stopping
// it: it writes in project/INBOX.md (git-ignored; plain words: tasks to add, change or
// drop, review feedback, "stop after X") and edits no tracked file while the run goes.
// Agents use the file only through tools/inbox.py, so that it can be written in at any
// time: the janitor and the planner ask it whether a note is open, and an "intake" step
// folds the open notes into TASKS.md before what comes next, then ticks them. An agent
// already at work is not told.
//
// args: a string is the PO's goal (same as { goal }), or an object, all optional:
//   goal              the PO's goal in their words: task ids or ranges ("T26.1-T26.4",
//                     "T24.9, T27.2"), a milestone ("M26"), backlog items ("the
//                     terminal hand-off bug in agent-proposed.md", "nahoj.md's first
//                     two"), a request with no task yet ("p-strings like xonsh's"),
//                     stops ("no review", "stop after T26.2"). Empty: all of
//                     TASKS.md, its startable unticked tasks and the PO's notes.
//   maxReviews        units reviewed before stopping (default 10)
//   fixRounds         fix + check rounds per unit before what is left is moved out
//                     (default 2)
//   firstInstruction  text appended to the first implementer's prompt
//   priorReports      implementer reports of the current unit made before this run
// ---------------------------------------------------------------------------

const A = typeof args === 'string' ? { goal: args } : (args || {})
const GOAL = (A.goal || '').trim()
let maxReviews = A.maxReviews || 10 // one more for each intake that adds tasks
const FIX_ROUNDS = A.fixRounds || 2
const REPO = '/home/jg/perso/soft/shell/xoxo'
const GP = 'general-purpose'
const SONNET_TRAILER = 'Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>'
const OPUS_TRAILER = 'Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>'

const COMMON = `
Repo: ${REPO}, branch main. xoxo is past its MVP and is the PO's daily shell; work is
incremental. The PO is not available during this run: your structured output is your
only channel back, and project/STATUS.md is what they read when they return.
- AGENTS.md says where each kind of fact lives and how decisions, STATUS.md and task
  texts work; project/TASKS.md "Conventions for implementers" has the commands and checks.
  Follow them; this prompt only adds what the run needs.
- project/skills/ (xoxo-testing, xoxo-perf, xoxo-syntax-compiler, xoxo-runtime,
  xoxo-hands-on, xoxo-review): notes by kind of work. Read the ones that match yours.
- Nothing waits for the PO: when a choice is theirs (meaning of the language, a
  user-visible default with real alternatives), build the option you judge best and ask
  as AGENTS.md says.
- Never touch the PO's real HOME (xoxo-hands-on: in agent-tui the variables go inside
  the command, after \`env\`, and \`echo $HOME\` comes first).
- Long commands: Bash with run_in_background, then wait for the notification. Never a
  \`while pgrep -f …\` loop (it matches itself and never ends). When you finish, nothing
  you started still runs (tests, REPLs, agent-tui sessions).
- git: never push, amend or rewrite; stage your own files by path. Trailer:`

const SONNET_COMMON = `${COMMON} \`${SONNET_TRAILER}\`.`
const OPUS_COMMON = `${COMMON} \`${OPUS_TRAILER}\`.`

const added = [] // what the intake steps added to the goal
let inbox = false // the janitor saw open notes in project/INBOX.md
let intakes = 0 // in a row: a note that never gets ticked must not hold the run
let openUnit = '' // the unit the planner last chose, until it closes

function goalText() {
  const goal = GOAL ? `\nThe PO's goal for this run: "${GOAL}"\n` : '\nThe PO gave no goal: the work is all of project/TASKS.md: its startable unticked tasks and the PO\'s notes not yet made tasks, which are to be planned and then done.\n'
  return added.length ? `${goal}Added to the goal during the run: ${added.join('; ')}\n` : goal
}

// ----------------------------------------------------------------- schemas

const PLAN_SCHEMA = {
  type: 'object',
  properties: {
    state: { type: 'string', enum: ['design', 'implement', 'review', 'fix', 'check', 'done'] },
    unit: { type: 'string', description: 'the review unit: "M26", or loose task ids "T24.9, T27.2"' },
    tasks: { type: 'array', items: { type: 'string' }, description: 'task ids of the unit' },
    batches: {
      type: 'array',
      description: 'implement only: sessions of task ids, in order',
      items: { type: 'array', items: { type: 'string' } },
    },
    design: { type: 'string', description: 'design only: what to design or detail' },
    reason: { type: 'string', description: 'one line' },
    inbox: { type: 'boolean', description: 'tools/inbox.py check says yes' },
  },
  required: ['state', 'unit', 'tasks', 'batches', 'reason', 'inbox'],
}

const INTAKE_SCHEMA = {
  type: 'object',
  properties: {
    commit: { type: 'string', description: '"" if nothing was committed' },
    tasks: { type: 'array', items: { type: 'string' }, description: 'ids of the tasks and review fixes added or reopened' },
    goal: { type: 'string', description: 'one line: what is now part of the run; "" if nothing' },
    stop: { type: 'boolean', description: 'true only if a note asks the run to stop now' },
    summary: { type: 'string' },
  },
  required: ['commit', 'tasks', 'goal', 'stop', 'summary'],
}

const DESIGN_SCHEMA = {
  type: 'object',
  properties: {
    commit: { type: 'string' },
    tasks: { type: 'array', items: { type: 'string' }, description: 'ids of the tasks written or detailed' },
    safe_to_build: { type: 'boolean', description: 'can the tasks start before the PO answers?' },
    summary: { type: 'string' },
    po_questions: { type: 'array', items: { type: 'string' } },
  },
  required: ['commit', 'tasks', 'safe_to_build', 'summary', 'po_questions'],
}

const IMPL_SCHEMA = {
  type: 'object',
  properties: {
    status: { type: 'string', enum: ['done', 'blocked', 'stop', 'failed'] },
    commits: { type: 'array', items: { type: 'string' }, description: '"hash title"' },
    report: {
      type: 'string',
      description: 'per task: deviations and open points for the reviewer; checks run and their results; flaky rows; hands-on checks',
    },
    blocker: {
      type: 'object',
      properties: {
        task: { type: 'string' },
        problem: { type: 'string', description: 'with file:line or numbers' },
        options: { type: 'string', description: 'each with its consequences' },
        recommendation: { type: 'string' },
        tree: { type: 'string', description: 'clean, or which partial work is uncommitted' },
      },
      required: ['task', 'problem', 'options', 'recommendation', 'tree'],
    },
    stop_reason: { type: 'string', description: 'stop only: why the work should not go on' },
  },
  required: ['status', 'commits', 'report'],
}

const ARBITER_SCHEMA = {
  type: 'object',
  properties: {
    decision: { type: 'string', enum: ['continue', 'stop'] },
    instruction: { type: 'string', description: 'for the implementer: what to do, which files' },
    recorded: { type: 'string', description: 'decision entry number and STATUS line, or "not worth an entry"' },
  },
  required: ['decision', 'instruction', 'recorded'],
}

const REVIEW_SCHEMA = {
  type: 'object',
  properties: {
    verdict: { type: 'string' },
    commit: { type: 'string' },
    next: { type: 'string', enum: ['fix', 'closed', 'stop'] },
    fixes: { type: 'array', items: { type: 'string' }, description: 'ids of the review fixes written (R1, …)' },
    moved: { type: 'array', items: { type: 'string' }, description: 'findings moved out of the unit, with where and why' },
    summary: { type: 'string', description: 'at most 15 lines' },
    po_questions: { type: 'array', items: { type: 'string' } },
  },
  required: ['verdict', 'commit', 'next', 'fixes', 'moved', 'summary', 'po_questions'],
}

const CHECK_SCHEMA = {
  type: 'object',
  properties: {
    next: { type: 'string', enum: ['closed', 'fix', 'stop'] },
    commit: { type: 'string' },
    fixes: { type: 'array', items: { type: 'string' }, description: 'fix only: ids of the new review fixes' },
    moved: { type: 'array', items: { type: 'string' } },
    summary: { type: 'string' },
  },
  required: ['next', 'commit', 'summary'],
}

const HYGIENE_SCHEMA = {
  type: 'object',
  properties: {
    tree: { type: 'string', description: '"clean" or the git status lines' },
    killed: { type: 'array', items: { type: 'string' } },
    real_home: { type: 'array', items: { type: 'string' }, description: 'step 4: "mtime path" lines, empty if none' },
    notes: { type: 'string' },
    inbox: { type: 'boolean', description: 'step 5' },
  },
  required: ['tree', 'killed', 'real_home', 'notes', 'inbox'],
}

// ----------------------------------------------------------------- prompts

function planPrompt(history) {
  const done = history.filter(h => h.step !== 'plan' && h.step !== 'hygiene')
    .map(h => `${h.step} ${h.what || ''}: ${h.result || ''}`)
  return `You are the planner of an xoxo run. Change nothing.
${goalText()}
Steps already taken in this run: ${done.length ? done.join('; ') : '(none)'}
Read ${REPO}/project/TASKS.md, project/STATUS.md and \`git log --oneline -30\`.
${openUnit ? `Open unit, chosen earlier in this run: ${openUnit}. Keep its boundary unless there is a reason to move it.\n` : ''}Backlog items the goal names are in project/backlog/ (nahoj.md, agent-proposed.md); they
have no task text until the "design" step makes them tasks.
Whatever the PO wrote in TASKS.md is to be done. Text there that is not a task yet (notes,
a "To plan" section, a rough bullet, a pasted session) has no task text either: it is
work to plan with "design" and then implement, not background reading and not something
to wait for the PO to ask for.
Find the current *unit*: the work one review covers. Use judgement: usually about 5
tasks, fewer when they are large or risky, more when they are small and alike. A unit
never mixes repos (xoxo's tasks and Xonsh's are separate units) or unrelated concerns,
and reviewing early is better when later tasks build on these. A milestone may thus be
several units, cut in TASKS.md order; a small one is one unit. Loose tasks are grouped
the same way. A closed unit's task texts are gone from TASKS.md, so the current unit is
among the texts still there: the ticked ones not yet reviewed, then the unticked ones up
to the boundary. Name it "M26" (a whole milestone), "M26 T26.1-T26.5" (part of one) or
by its task ids. The goal bounds everything: never a task, review or step outside it.
Answer the first that applies:
- "fix": the unit has a "Review <unit>" commit and an unticked item in its "Review
  fixes" list in TASKS.md.
- "check": the unit's review fixes are all ticked but the unit is not closed (its task
  texts are still in TASKS.md, no "Close <unit>" commit after them).
- "review": every task of the unit is ticked (except one waiting for the PO), and no
  "Review <unit>" commit comes after them; unless the goal says no review.
- "design": the goal asks for work that has no task text yet (a note in TASKS.md, a
  backlog item, a request), or the next task is a
  design task, says it needs a design first, or is an outline too vague for an
  implementer to follow to the letter. Say what to design in \`design\`: the need, not a
  solution.
- "implement": the unit has unticked tasks that can start. Leave out tasks marked SKIP,
  tasks waiting for a PO answer that has not come, and tasks whose prerequisites are
  unticked. Group them, in TASKS.md order, into sessions: 2-4 small tasks, a large task
  or one touching the core compile path alone (or with one small task).
  Notes come after the tasks already written; take them a unit's worth at a time.
- "done": the goal is reached (with no goal: no unticked task and no unplanned note is
  left in TASKS.md); or what remains is outside it, waits for the PO, or is
  not worth doing now (say which). When unsure between "done" and starting something
  the goal may not cover, "done".
Output: state, unit, tasks (ids of the unit), batches ([] unless implement), design (if
design), reason (one line), inbox (true if \`python3 ${REPO}/tools/inbox.py check\` prints
"yes"; do not open the file, its notes are not yours to act on).`
}

function intakePrompt() {
  return `The manager of this xoxo run left notes in project/INBOX.md: the PO's feedback and
instructions, to fold into the plan. You plan; you don't implement.
${SONNET_COMMON}${goalText()}
1. \`python3 tools/inbox.py take\` prints the open notes, each under its id (it may first
   wait a minute or two for the manager to pause). Never edit, move or delete INBOX.md
   yourself: the manager may be writing in it. No note printed: nothing to do.
2. Read project/TASKS.md, project/STATUS.md, \`git log --oneline -20\`, and the docs and
   code the notes touch. An interrupted intake may have folded some notes already: do not
   add them twice. Put each note where the run will act on it: a new, changed or deleted
   task in the running unit's section; an item of its "Review fixes" list if that list is
   open; a new task or milestone if the unit is closed. Write task texts as the others: an
   implementer follows them to the letter. A note that changes intent also goes to the
   design and project/decisions.md.
3. Commit \`Plan: <topic>\`, your files by path.
4. \`python3 tools/inbox.py done <id> …\` with every id printed, also those that needed no
   change. One reported as edited since then comes back at the next intake: leave it.
Output: commit, tasks, goal, stop, summary.`
}

function designPrompt(what) {
  return `You are the designer of an xoxo change: find what should be built, then write the tasks
that build it. No code.
${SONNET_COMMON}${goalText()}
What to design: ${what}
Read project/TASKS.md (format and depth: Concern, Do, Done, Files; the conventions),
project/STATUS.md, project/INTENT.md, the docs and decisions the work touches (search
project/decisions.md for the construct or module first), and the code. Probe today's
behaviour (\`uv run xoxo -c …\`, \`--dump tokens\`).
- The design comes first. Start from the need behind the PO's words and from examples of
  what a user types and gets, the awkward cases included. Then each real question, with
  options, consequences and your choice (closest to Python, then xonsh, unless the shell
  side argues otherwise), and how it fits the code. Work that is only to detail, with no
  open question, needs no design text: go to the tasks.
- Its home is the task text (or the top of the milestone's section) and, for the choices
  worth an entry, the decisions (AGENTS.md says which and how short); not a separate
  document, though a long study may go to project/notes/. The PO's questions as in
  AGENTS.md; say what is safe to build before they answer.
- Then the tasks, so that Sonnet implementers can follow them to the letter.
  Each says where the new behaviour goes (docs, case files or tables, code) and
  ends with what proves it done. Mark a task that applies only after a PO answer.
- A feature that takes several tasks is a milestone, numbered as the Conventions say
  ("Milestones"); the design they share goes at the top of its section. Order its tasks
  so that it cuts into review units of about 5: a concern together, Xonsh apart from xoxo.
- If the work is small and clear once written, say so in the task ("one session").
- A note in TASKS.md made into tasks: delete the note's text in the same commit, once the
  tasks carry all of it (its examples included). Leave the notes you were not asked to
  write.
- A backlog item (project/backlog/) made into a task: as its file's header says, in the
  same commit. Unrelated tasks stay loose: no milestone to hold them.
Rewrite project/STATUS.md. One commit \`Plan <unit or topic>\` (or
\`<task id>: design\`) with a short body.
Output: commit, tasks, safe_to_build (false only if nothing can start before the PO
answers), summary, po_questions.`
}

function implPrompt(unit, batch, extra) {
  return `You are an xoxo implementer. Your tasks, in order: ${batch.join(', ')} (unit
${unit}). One commit per task; stop after the last one.
${SONNET_COMMON}
Read TASKS.md "Conventions for implementers" and follow them exactly (commit format,
which checks a task needs), each task's section and what it cites, then
\`git log -8 --stat\`.
State: a task ticked in the committed TASKS.md (\`git show HEAD:project/TASKS.md\`) is
done, skip it. Uncommitted changes come from an interrupted attempt at the first task
not ticked in HEAD: read the diff, continue it if sound, else \`git stash\` it and say so.
Per task: do what it says; a new behaviour goes to the docs, the case files or tables,
and the code, each in its home (AGENTS.md); a choice worth tracking gets a decision
entry. In your last commit, rewrite project/STATUS.md.
Status "blocked" instead of improvising when the task, the docs or the code are wrong,
ambiguous or incomplete for it, a budget cannot be met, or a test fails that was passing
before: leave the tree clean or with that task's partial work uncommitted, and fill
\`blocker\`. Do not stop for what you can decide within the task. Status "stop" when the
task turns out pointless or harmful as written (say why in stop_reason).
${extra ? 'Instruction from the orchestrator: ' + extra : ''}
Output: status, commits, report (compact), blocker or stop_reason.`
}

function arbiterPrompt(unit, r) {
  return `You are the arbiter for xoxo unit ${unit}: an implementer stopped on a gap, and
you decide it in the PO's absence.
${OPUS_COMMON}
The stop: ${JSON.stringify(r.blocker)}
The implementer's report: ${r.report}
Read what you need (code, docs, decisions, TASKS.md, \`git diff\`, a probe with
\`uv run xoxo -c …\`). Pick the option you judge best: weigh the docs, Python and
xonsh, the everyday-shell experience and the cost of changing it later. Record it
where AGENTS.md says: a decision entry if it is worth one, a short code comment if it is minor; the
task text if it was wrong; a STATUS.md line if the PO should know or decide (AGENTS.md). Do not commit: the implementer commits your edits with its task.
Answer "stop" only when no option is safe to build (the gap needs a redesign beyond the
unit, or any option would be costly to undo).
Output: decision, instruction (precise: what to do, which files, that your edits go in
its commit), recorded.`
}

const CHECKS = `Run the checks the Conventions ask; those for the end of a milestone
   only in its last unit, before that the ones the changes call for.`

function reviewPrompt(unit, tasks, reports, arbitrations) {
  return `You review xoxo unit ${unit} (tasks ${tasks.join(', ')}). Sonnet implementers wrote
it. Your job is to bring it to done, not to plan later work.
${OPUS_COMMON}${goalText()}
Read the skill xoxo-review, the tasks' texts, the unit's commits, the docs, decisions and
code they touch. Scale the review to the unit: a doc change gets a careful reading, a
language change a hands-on session and the full checks.
Implementers' reports: ${reports.length ? reports.join('\n---\n') : '(none collected in this run: read the commit bodies)'}
Arbitrations: ${arbitrations.length ? arbitrations.join('\n---\n') : '(none)'}
1. Review against the tasks and AGENTS.md: correctness, the everyday-shell experience,
   each fact in its home and not repeated, concision (AGENTS.md, Writing), layering,
   tests that can fail, dead code. Try the program. Judge each deviation: accept it
   (recorded where it belongs) or make it a fix. ${CHECKS}
   If earlier units of the milestone are closed, review how this one fits them, not them.
2. Each finding is one of:
   - a fix: written in TASKS.md, in the milestone's section (loose tasks: in a section
     \`## Review fixes: ${unit}\` after them), as a list "Review fixes" of unticked items \`- [ ] R1 <title>\`, each with what, where and what proves it done,
     precise enough for Sonnet. A one-line fix you can check now may go in your commit
     instead.
   - moved: too large for the unit or outside its concern: to
     project/backlog/agent-proposed.md, or a new task if the goal covers it, with why. Not a way to skip work the unit owes.
   - a PO question: as in AGENTS.md (in the task, a STATUS.md line).
3. No fixes left: close the unit in the same commit (below). Otherwise rewrite
   STATUS.md (the fixes are in TASKS.md: point to them).
4. One commit \`Review ${unit}\`, a bullet body.
Closing a unit: delete the texts of its tasks (and of its Review fixes list) from
TASKS.md (a milestone's heading and shared text stay until its last unit closes); its "State" line says where git keeps them (\`git show <hash>:project/TASKS.md\`,
the commit before the deletion); a task kept for the PO (waiting for their reading or
answer) stays. Rewrite STATUS.md.
Output: verdict, commit, next ("fix"; "closed"; "stop" if the unit should not go on,
say why), fixes, moved, summary, po_questions.`
}

function fixPrompt(unit) {
  return `You do the review fixes of xoxo unit ${unit}: the unticked items of its "Review
fixes" list in project/TASKS.md, in order.
${SONNET_COMMON}
Read TASKS.md "Conventions for implementers" (checks), the list, and the review commit
(\`git log --grep '^Review ${unit}' -1\`, then git show). Same state rules as
implementers: an item ticked in HEAD is done; uncommitted changes are an interrupted
attempt at the first unticked item.
Commits: one per item, \`${unit} review: R<n> <title>\`, or one \`${unit} review: fixes\`
when the items are small; tick each item in its commit. Do not delete task texts (the
checker closes the unit). In your last commit, rewrite STATUS.md's resume point.
Status "blocked" with \`blocker\` when an item is wrong or ambiguous, as for a task.
Output: status, commits, report (per item: what changed, checks run), blocker.`
}

function checkPrompt(unit, round, lastRound) {
  return `You check the review fixes of xoxo unit ${unit} (round ${round}) and close the unit.
${OPUS_COMMON}
Read the "Review fixes" list in TASKS.md, the review commit and the fix commits since it
(\`git log --oneline\`). For each item: is it done as written, does what proves it pass?
Try the program where an item changed behaviour. ${CHECKS}
- All good, or only trivial things you fix and check yourself: close the unit (delete
  the texts of its tasks and of its Review fixes list from TASKS.md (a milestone's
  heading and shared text stay until its last unit closes), its "State" line
  says where git keeps them; a task kept for the PO stays; STATUS.md rewritten). One commit \`Close ${unit}\`.
${lastRound
  ? `- This is the last round: do not add fixes. What is still wrong is moved: a new task
  if it is in the goal, else project/backlog/agent-proposed.md or a STATUS.md question,
  with why. Then close.`
  : `- An item not done, or a new problem a fix made: add it as a new unticked item to the
  list, rewrite STATUS.md's resume point, commit \`Review ${unit}: round ${round + 1}\`.`}
Output: next ("closed"; "fix" if you added items; "stop" if the unit should not go on,
say why), commit, fixes (new ids), moved, summary.`
}

const HYGIENE_PROMPT = `Check ${REPO} after a session; you are a janitor, not a developer.
1. \`git -C ${REPO} status --short\`: report it. Change nothing in the repo.
2. Leftover processes: \`ps -eo pid,ppid,etime,cmd\`. Kill (plain \`kill PID\`) only:
   shell wait loops whose command contains "pgrep -f" (they never end), with their
   \`sleep\` children; pytest runs; \`python -m xoxo\` processes. Never kill the
   agent-tui daemon, an IDE, a terminal, or anything you are not sure is a leftover.
3. agent-tui: list its sessions; if stopped or stale ones remain, clean them up
   (its cleanup command with --yes).
4. The PO's real home: run
   \`find ~/.config/xoxo ~/.local/state/xoxo ~/.cache/xoxo -mmin -180 ! -path '*/.local/state/xoxo/history*' -printf '%TY-%Tm-%Td %TH:%TM %p\\n' 2>/dev/null | sort | tail -20\`
   and report its lines as they are. Do not open, change or delete these files (the
   PO uses xoxo too). The history file is left out on purpose: xoxo is the PO's login
   shell, so it changes all the time.
5. \`python3 ${REPO}/tools/inbox.py check\`: inbox is true if it prints "yes". Do not open
   the file.
Output: tree ("clean" or the status lines), killed (one "pid cmd" per entry), real_home
(step 4's lines), notes, inbox.`

// ----------------------------------------------------------------- loop

const history = []
let reports = A.priorReports ? [A.priorReports] : []
let arbitrations = []
let reviews = 0
let firstInstruction = A.firstInstruction || ''

function stop(reason, more) {
  log(`stop: ${reason}`)
  return Object.assign({ stopped: reason, reviews, history }, more || {})
}

function lowBudget() {
  return budget.total && budget.remaining() < 150_000
}

async function hygiene(after) {
  const h = await agent(HYGIENE_PROMPT, {
    label: `hygiene after ${after}`, phase: 'Hygiene', schema: HYGIENE_SCHEMA,
    model: 'haiku', effort: 'low', agentType: GP,
  })
  if (!h) return
  if (h.inbox) inbox = true
  history.push({ step: 'hygiene', what: after, result: h.tree })
  if (h.tree !== 'clean') log(`tree not clean after ${after}: ${h.tree}`)
  if (h.real_home.length) log(`real home changed (last 3 h) after ${after}: ${h.real_home.length} entries`)
}

// Folds the manager's notes into the plan. Returns null, or a stop() result.
async function intake() {
  inbox = false
  const r = await agent(intakePrompt(), {
    label: 'intake', phase: 'Intake', schema: INTAKE_SCHEMA, model: 'sonnet', agentType: GP,
  })
  if (!r) return stop('agent unavailable (intake): its notes are still open in project/INBOX.md')
  history.push({ step: 'intake', what: r.tasks.join(', '), result: r.commit })
  log(`intake: ${r.summary}`)
  if (r.goal) added.push(r.goal)
  if (r.tasks.length) maxReviews++
  await hygiene('intake')
  return r.stop ? stop(`asked by the manager: ${r.summary}`) : null
}

// One Sonnet session (implement or fix), with up to two arbitrations on a block.
// Returns null when it went through, or a stop() result.
async function session(kind, unit, label, makePrompt) {
  let extra = firstInstruction
  firstInstruction = ''
  for (let attempt = 0; attempt < 3; attempt++) {
    const r = await agent(makePrompt(extra), {
      label: `${label}${attempt ? ' (again)' : ''}`, phase: kind === 'fix' ? 'Fix' : 'Implement',
      schema: IMPL_SCHEMA, model: 'sonnet', agentType: GP,
    })
    if (!r) return stop(`agent unavailable (${kind})`, { unit })
    history.push({ step: kind, what: label, result: `${r.status}; ${r.commits.join('; ')}` })
    reports.push(`[${label}] ${r.status}; commits: ${r.commits.join('; ')}\n${r.report}`)
    if (r.status === 'done') { await hygiene(label); return null }
    if (r.status === 'stop') { await hygiene(label); return stop(`${label}: ${r.stop_reason || 'stopped'}`, { report: r.report }) }
    if (r.status === 'failed' || !r.blocker) return stop(`${label} failed`, { report: r.report })

    const a = await agent(arbiterPrompt(unit, r), {
      label: `arbitrate ${r.blocker.task}`, phase: 'Arbitrate', schema: ARBITER_SCHEMA,
      model: 'opus', agentType: GP,
    })
    if (!a) return stop('agent unavailable (arbitrate)', { blocker: r.blocker })
    history.push({ step: 'arbitrate', what: r.blocker.task, result: `${a.decision} (${a.recorded})` })
    arbitrations.push(`${r.blocker.task}: ${r.blocker.problem}\n-> ${a.decision}: ${a.instruction} (${a.recorded})`)
    if (a.decision === 'stop') return stop('a gap needs the PO', { blocker: r.blocker, arbiter: a })
    extra = `the arbiter answered your earlier stop on ${r.blocker.task}: ${a.instruction}`
  }
  return stop(`${label}: still blocked after two arbitrations`)
}

// Fix and check rounds until the unit is closed. `round` is the next check's number.
async function finish(unit, round) {
  for (; round <= FIX_ROUNDS; round++) {
    const s = await session('fix', unit, `fix ${unit} #${round}`, extra =>
      fixPrompt(unit) + (extra ? '\nInstruction from the orchestrator: ' + extra : ''))
    if (s) return s
    if (lowBudget()) return stop('token budget low (fixes done, not checked)', { unit })
    const c = await agent(checkPrompt(unit, round, round >= FIX_ROUNDS), {
      label: `check ${unit} #${round}`, phase: 'Check', schema: CHECK_SCHEMA,
      model: 'opus', agentType: GP,
    })
    if (!c) return stop('agent unavailable (check)', { unit })
    history.push({ step: 'check', what: unit, result: `${c.next} ${c.commit}` })
    await hygiene(`check ${unit}`)
    if (c.next === 'closed') { log(`${unit} closed`); return null }
    if (c.next === 'stop') return stop(`check of ${unit}: ${c.summary}`, { check: c })
  }
  return stop(`${unit}: fixes still open after ${FIX_ROUNDS} rounds`)
}

function resetUnit() {
  openUnit = ''
  reports = []
  arbitrations = []
}

for (let round = 0; round < 80; round++) {
  if (lowBudget()) return stop('token budget low')
  const plan = await agent(planPrompt(history), {
    label: `plan #${round}`, phase: 'Plan', schema: PLAN_SCHEMA,
    model: 'sonnet', effort: 'low', agentType: GP,
  })
  if (!plan) return stop('agent unavailable (plan)')
  history.push({ step: 'plan', what: plan.unit, result: plan.state })
  log(`${plan.unit}: ${plan.state}${plan.batches.length ? ' ' + JSON.stringify(plan.batches) : ''} (${plan.reason})`)
  const unit = plan.unit
  if (plan.state !== 'done') openUnit = `${unit} (tasks ${plan.tasks.join(', ')})`

  // Before anything, "done" included: the notes may change what comes next.
  if ((plan.inbox || inbox) && intakes < 3) {
    intakes++
    const s = await intake()
    if (s) return s
    continue
  }
  intakes = 0

  if (plan.state === 'done') return stop(plan.reason)

  if (plan.state === 'design') {
    const d = await agent(designPrompt(plan.design || plan.reason), {
      label: `design ${unit}`, phase: 'Design', schema: DESIGN_SCHEMA, model: 'sonnet', agentType: GP,
    })
    if (!d) return stop('agent unavailable (design)')
    history.push({ step: 'design', what: d.tasks.join(', '), result: d.commit })
    await hygiene(`design ${unit}`)
    openUnit = ''
    if (!d.safe_to_build) return stop('the design waits for the PO', { design: d })
    continue
  }

  if (plan.state === 'implement') {
    if (!plan.batches.length) return stop('planner gave no batch', { plan })
    for (const batch of plan.batches) {
      const s = await session('implement', unit, `impl ${batch.join('+')}`, extra => implPrompt(unit, batch, extra))
      if (s) return s
      if (lowBudget()) return stop('token budget low')
      if (inbox) break // plan again: the later batches may be stale
    }
    continue
  }

  if (plan.state === 'review') {
    if (reviews >= maxReviews) return stop(`review cap (${maxReviews}) reached; next: review ${unit}`)
    const rv = await agent(reviewPrompt(unit, plan.tasks, reports, arbitrations), {
      label: `review ${unit}`, phase: 'Review', schema: REVIEW_SCHEMA, model: 'opus', agentType: GP,
    })
    if (!rv) return stop('agent unavailable (review)')
    reviews++
    history.push({ step: 'review', what: unit, result: `${rv.next} ${rv.commit}; fixes ${rv.fixes.join(' ')}` })
    await hygiene(`review ${unit}`)
    if (rv.next === 'stop') return stop(`review of ${unit}: ${rv.summary}`, { review: rv })
    if (inbox) { // notes sent during the review can join its fixes
      const s = await intake()
      if (s) return s
    }
    if (rv.next === 'fix') {
      const f = await finish(unit, 1)
      if (f) return f
    }
    resetUnit()
    continue
  }

  if (plan.state === 'fix' || plan.state === 'check') {
    // Resuming a unit reviewed in an earlier run.
    if (plan.state === 'check') {
      const c = await agent(checkPrompt(unit, 1, FIX_ROUNDS <= 1), {
        label: `check ${unit}`, phase: 'Check', schema: CHECK_SCHEMA, model: 'opus', agentType: GP,
      })
      if (!c) return stop('agent unavailable (check)')
      history.push({ step: 'check', what: unit, result: `${c.next} ${c.commit}` })
      await hygiene(`check ${unit}`)
      if (c.next === 'stop') return stop(`check of ${unit}: ${c.summary}`, { check: c })
      if (c.next === 'closed') { resetUnit(); continue }
    }
    const f = await finish(unit, plan.state === 'check' ? 2 : 1)
    if (f) return f
    resetUnit()
    continue
  }

  return stop(`unknown planner state ${plan.state}`)
}
return stop('round cap reached')
