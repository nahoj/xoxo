export const meta = {
  name: 'xoxo-milestones',
  description: 'xoxo: implement project/TASKS.md in Sonnet sessions of 2-4 tasks, arbitrate design gaps, review each milestone with Opus, then plan the next or stop',
  whenToUse: 'Unattended xoxo implementation runs; resumes from project/TASKS.md, project/STATUS.md and git',
  phases: [
    { title: 'Plan', detail: 'read TASKS/STATUS/git: what comes next', model: 'sonnet' },
    { title: 'Implement', detail: 'Sonnet, 2-4 tasks per session, one commit per task', model: 'sonnet' },
    { title: 'Arbitrate', detail: 'Opus settles a design gap an implementer reports', model: 'opus' },
    { title: 'Hygiene', detail: 'tree state, stray processes, agent-tui sessions', model: 'haiku' },
    { title: 'Review', detail: 'Opus milestone review: fixes as next tasks, next milestone detailed', model: 'opus' },
    { title: 'Design', detail: 'Opus design task (language change), folded into the docs', model: 'opus' },
    { title: 'Direction', detail: 'Opus picks the next post-MVP milestone, or stops', model: 'opus' },
  ],
}

// ---------------------------------------------------------------------------
// Orchestration of xoxo's build, as done by hand in the 2026-11-17/18 session:
//   plan -> implement (batches) -> [arbitrate on a stop] -> hygiene -> ... ->
//   review -> (design | implement | direction) -> ...
// State lives in the repo (project/TASKS.md ticks, STATUS.md, commits), never in this
// script, so a run can be resumed (resumeFromRunId) or restarted from scratch.
// Stops, with a reason, when: an agent is unavailable (quota), a decision needs
// the author, a review or design says nothing can proceed, the direction
// session sees no clear way forward, or args.maxMilestones reviews are done.
//
// args: a string is the author's goal for the run (same as { goal }), or an object,
// all fields optional:
//   goal              the author's goal in their words ("do up to T17.2, review, the
//                     fixes, stop"): it bounds what the planner batches and when it
//                     stops, and the reviewer and direction session read it
//   maxMilestones     reviews before stopping (default 3)
//   firstInstruction  text appended to the first implementer's prompt
//   backlog           polish items known to the orchestrator, for Direction
//   priorReports      implementer reports of the current milestone made before this
//                     run, for its review
//   priorArbitrations decisions taken during the current milestone before this run
// ---------------------------------------------------------------------------

const A = typeof args === 'string' ? { goal: args } : (args || {})
const GOAL = (A.goal || '').trim()
const MAX_MILESTONES = A.maxMilestones || 3
const REPO = '/home/jg/perso/soft/xonsh-stuff/xoxo'
const GP = 'general-purpose'

const COMMON = `
Repo: ${REPO}, branch main. xoxo is a shell that mixes Unix shell syntax and Python and
runs on the xonsh runtime. The author is not available during this run; your structured
output is your only channel back.
Rules for every role:
- Read AGENTS.md first; project/STATUS.md says where the project stands and lists the
  decisions waiting for the author (follow their interim choices).
- project/skills/ holds short notes by kind of work (xoxo-testing, xoxo-perf,
  xoxo-syntax-compiler, xoxo-runtime, xoxo-hands-on, xoxo-review), incomplete on purpose:
  read the ones that match your task. They are notes, not procedure; this prompt wins.
- Never touch the author's real HOME: every manual run uses a temp HOME, XDG_CONFIG_HOME,
  XDG_DATA_HOME, XDG_STATE_HOME, XDG_CACHE_HOME and TMPDIR (the test suite has a guard).
  agent-tui starts programs from its daemon, which does not see your shell's variables:
  \`HOME=$T/h agent-tui run …\` runs xoxo in the REAL home (the M11 review wrote the
  author's history file that way). Put the variables inside the command, as in
  tests/e2e/README.md "Setup": \`agent-tui run -- env HOME=$T/h XDG_…=… python -m xoxo\`,
  and type \`echo $HOME\` first in every session to check.
- Long commands: Bash with run_in_background, then wait for its notification. Never write
  \`while pgrep -f …\` loops: pgrep -f matches the loop's own command line, so they never
  end. When you finish, nothing you started may still run (tests, REPLs, agent-tui
  sessions: close them).
- git: never push, never amend or rewrite commits, stage your own files by path.
  Trailer: implementers \`Co-Authored-By: Claude Sonnet 5.5 <noreply@anthropic.com>\`;
  Opus roles \`Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>\`.
- project/SPEC.md is the author's language: edit it only where your role says so.
- Completion latency is a hard requirement (tested budgets); execution speed is not.`

// ----------------------------------------------------------------- schemas

const PLAN_SCHEMA = {
  type: 'object',
  properties: {
    milestone: { type: 'string', description: 'current milestone, e.g. "M9"' },
    state: { type: 'string', enum: ['implement', 'review', 'design', 'plan_next', 'done'] },
    batches: {
      type: 'array',
      description: 'implement only: sessions of 2-4 task ids, in order',
      items: { type: 'array', items: { type: 'string' } },
    },
    design_task: { type: 'string', description: 'design only: the task id' },
    reason: { type: 'string' },
  },
  required: ['milestone', 'state', 'batches', 'reason'],
}

const IMPL_SCHEMA = {
  type: 'object',
  properties: {
    status: { type: 'string', enum: ['done', 'blocked', 'failed'] },
    commits: { type: 'array', items: { type: 'string' }, description: '"hash title"' },
    report: {
      type: 'string',
      description: 'per task: deviations and open points for the reviewer; last full run counts and timings; seeds; budgets; flaky tests; agent-tui checks',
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
  },
  required: ['status', 'commits', 'report'],
}

const ARBITER_SCHEMA = {
  type: 'object',
  properties: {
    decision: { type: 'string', enum: ['continue', 'stop_for_author'] },
    instruction: { type: 'string', description: 'for the implementer: what to do, which files' },
    recorded: { type: 'string', description: 'decision number and where it is written' },
  },
  required: ['decision', 'instruction', 'recorded'],
}

const HYGIENE_SCHEMA = {
  type: 'object',
  properties: {
    tree: { type: 'string', description: '"clean" or the git status lines' },
    killed: { type: 'array', items: { type: 'string' } },
    real_home: { type: 'array', items: { type: 'string' }, description: 'step 4: "mtime path" lines, empty if none' },
    notes: { type: 'string' },
  },
  required: ['tree', 'killed', 'real_home', 'notes'],
}

const REVIEW_SCHEMA = {
  type: 'object',
  properties: {
    verdict: { type: 'string' },
    commit: { type: 'string' },
    next: { type: 'string', enum: ['implement', 'design', 'plan_next', 'stop_for_author'] },
    summary: { type: 'string', description: 'fix tasks, next tasks, test results; at most 25 lines' },
    author_decisions: { type: 'array', items: { type: 'string' } },
  },
  required: ['verdict', 'commit', 'next', 'summary', 'author_decisions'],
}

const DESIGN_SCHEMA = {
  type: 'object',
  properties: {
    commit: { type: 'string' },
    safe_to_build: { type: 'boolean', description: 'can the tasks you detailed start before the author answers?' },
    summary: { type: 'string' },
    author_decisions: { type: 'array', items: { type: 'string' } },
  },
  required: ['commit', 'safe_to_build', 'summary', 'author_decisions'],
}

const DIRECTION_SCHEMA = {
  type: 'object',
  properties: {
    decision: { type: 'string', enum: ['planned', 'no_clear_direction'] },
    commit: { type: 'string' },
    summary: { type: 'string' },
  },
  required: ['decision', 'summary'],
}

// ----------------------------------------------------------------- prompts

function goalText() {
  return GOAL ? `\nThe author's goal for this run: "${GOAL}"\n` : ''
}

function planPrompt(history) {
  const done = history.filter(h => h.step !== 'plan' && h.step !== 'hygiene').map(h =>
    h.step === 'implement' ? `implement ${h.batch.join('+')}: ${h.status}` :
    h.step === 'review' ? `review ${h.milestone}: ${h.commit}` :
    h.step === 'design' ? `design ${h.task}: ${h.commit}` :
    h.step === 'direction' ? `direction: ${h.decision} ${h.commit || ''}` :
    `${h.step} ${h.task || ''}: ${h.decision || ''}`)
  const goal = GOAL ? `
The author's goal for this run (it overrides the rules below): "${GOAL}"
- Batch only tasks the goal covers (by id, range or milestone; "fixes" after a review
  means the T<n>.0* tasks that review added). Never a task past the goal's last one.
- "review" only if the goal asks for that milestone's review; "design" or "plan_next"
  only if the goal covers that step.
- Answer "done" as soon as the goal is reached, or when the next step by the rules
  below is outside it. When unsure, "done": stopping early is cheap, overrunning is not.
Steps already taken in this run: ${done.length ? done.join('; ') : '(none)'}
` : ''
  return PLAN_PROMPT + goal
}

const PLAN_PROMPT = `You are the planner of an xoxo build run. Change nothing.
Read ${REPO}/project/TASKS.md (milestone table, each milestone's checklist), project/STATUS.md
(resume point, decisions waiting for the author) and \`git log --oneline -30\`.
Say what comes next:
- "implement": the current milestone has unticked tasks that can start. Leave out tasks
  conditional on an author answer that has not come ("only if decision N is answered …"),
  design tasks (they are "design") and tasks whose prerequisites are unticked. Group the
  startable tasks, in project/TASKS.md order and respecting each task's "Start", into sessions
  of 2-4 tasks; a task project/TASKS.md presents as large or as touching the core compile path
  gets a session alone or with one small task; the end-to-end task may close the last
  session.
- "review": every task of the current milestone is ticked, except conditional ones
  waiting for the author, and no commit whose subject starts with "Review <milestone>"
  comes after them.
- "design": the next task to start is a design task (an Opus session, no code).
- "plan_next": the last milestone is reviewed and project/TASKS.md has no later milestone with
  tasks to start.
- "done": none of the above.
Output: milestone, state, batches (task ids such as "T9.5"; [] unless implement),
design_task (if design), reason (one line).`

function implPrompt(milestone, batch, extra) {
  return `You are an implementer for xoxo milestone ${milestone}. Your tasks, in order:
${batch.join(', ')}. One commit per task; stop after the last one.
${COMMON}
Read: project/TASKS.md "Conventions for implementers" (commands, commit format, which checks a
task needs: follow them exactly), the ${milestone} section header and each task's
section, with the ARCHITECTURE/SPEC sections and §17 decisions it cites; then
\`git log -8 --stat\`.
State: a task ticked in the committed project/TASKS.md (\`git show HEAD:project/TASKS.md\`)
is done, skip it; a tick that is only in the working tree is not. Uncommitted changes in
the tree come from an interrupted earlier attempt at the first task of your list not
ticked in HEAD:
read the diff, continue it if sound, else \`git stash\` it and say so.
Per task: implement exactly what it says (what it does not cover stays "not implemented
yet"); run the checks the conventions require (seeds 1-6 after a change in syntax/,
compiler/ or completion/; \`-m perf\` and the 3.13 suite where the conventions ask);
commit \`T<id>: <title>\` with a short body (what, deviations, why) and the trailer, the
checkbox ticked in the same commit. Small factual corrections to project/ARCHITECTURE.md go in
the task's commit; design changes do not. Interactive behaviour: agent-tui (Skill tool,
skill "agent-tui").
Status "blocked" instead of improvising when ARCHITECTURE/TASKS is wrong, ambiguous or
incomplete for the task, a budget cannot be met, a pre-existing test fails, or the suite
is flaky beyond one perf re-run: leave the tree clean or with that task's partial work
uncommitted, and fill \`blocker\`. Do not stop for what you can decide within the task.
${extra ? 'Instruction from the orchestrator: ' + extra : ''}
Output: status, commits, report (compact), blocker if blocked.`
}

function arbiterPrompt(milestone, r) {
  return `You are the arbiter for xoxo milestone ${milestone}, acting as the author's
delegate: an implementer stopped on a gap, and you decide it.
${COMMON}
The stop: ${JSON.stringify(r.blocker)}
The implementer's report: ${r.report}
Read what you need (code, ARCHITECTURE, SPEC, TASKS, \`git diff\`, a probe with
\`uv run xoxo -c …\`). Pick the option closest to SPEC and to Python/xonsh behaviour and
cheapest to change later. Record it: a §17 row in project/ARCHITECTURE.md (next free number,
Confirm "yes (light)", or "author" when it picks between real alternatives of meaning),
the ARCHITECTURE section it changes, and a line in project/STATUS.md. Do not commit: the
implementer commits your edits with its task. Answer "stop_for_author" only when the
decision would change SPEC in a way no author decision covers, or the gap needs a
redesign.
Output: decision, instruction (precise: what to do, which files, that your doc edits go
in its commit), recorded.`
}

const HYGIENE_PROMPT = `Check ${REPO} after an implementation session; you are a janitor,
not a developer.
1. \`git -C ${REPO} status --short\`: report it. Change nothing in the repo.
2. Leftover processes: \`ps -eo pid,ppid,etime,cmd\`. Kill (plain \`kill PID\`) only:
   zsh -c wait loops whose command contains "pgrep -f" (they never end), with their
   \`sleep\` children; pytest runs; \`python -m xoxo\` processes. Never kill the
   agent-tui daemon, an IDE, a terminal, or anything you are not sure is a leftover.
3. agent-tui: list its sessions; if stopped or stale ones remain, clean them up
   (its cleanup command with --yes).
4. The author's real home: run
   \`find ~/.config/xoxo ~/.local/state/xoxo ~/.cache/xoxo -mmin -180 ! -path '*/.local/state/xoxo/history*' -printf '%TY-%Tm-%Td %TH:%TM %p\\n' 2>/dev/null | sort | tail -20\`
   and report its lines as they are. Do not open, change or delete these files (the
   author uses xoxo too; the orchestrator judges). The history file is left out on
   purpose: xoxo is the author's login shell, so it changes all the time.
Output: tree ("clean" or the status lines), killed (one "pid cmd" per entry), real_home
(step 4's lines), notes.`

function reviewPrompt(milestone, reports, arbitrations) {
  return `You are the reviewer of xoxo milestone ${milestone}. Sonnet implementers wrote it;
your review closes it, and your plan is what the next implementers follow to the letter,
so it must be precise.
${COMMON}${goalText()}
Read: project/STATUS.md, project/TASKS.md (Conventions, all of ${milestone}, any later milestone),
the project/ARCHITECTURE.md sections the milestone touched and §17, §18, §20, project/SPEC.md and
XONSH.md as needed, the previous review (\`git log --grep '^Review' -1\`, then git show)
for shape and depth, and the milestone's commits.
Implementers' reports: ${reports.length ? reports.join('\n---\n') : '(none collected in this run: read the commit bodies)'}
Arbitrations: ${arbitrations.length ? arbitrations.join('\n---\n') : '(none)'}
Job:
1. Review against TASKS and ARCHITECTURE: correctness, layering, duplication, dead code,
   test quality, everyday-shell experience. Try the real program (\`uv run xoxo -c\`,
   scripts, the REPL through agent-tui). Run the full suite, \`-m perf\`, the 3.13 suite and seeds
   1-6; report a flaky test as a finding. Judge each deviation: accept and
   record it, or make it a fix.
2. project/ARCHITECTURE.md: deviations, the "Updated after…" line, §17 rows with Confirm values.
3. project/TASKS.md: the fixes as the next milestone's first tasks (T<n>.0a/b/…, one concern
   each). The next milestone: if detailed, check it against what changed; if an outline
   whose first task is a design task, leave it to the design session; if an outline
   otherwise, detail it in the usual format and depth (last task: end to end);
   if none exists, put the fixes in a new milestone and leave its scope to the direction
   session.
4. project/STATUS.md: progress, resume point, decisions waiting for the author (new ones
   with options and interims; drop resolved ones), and a "since you left" summary of at
   most 5 lines at the top (the author reads it first).
5. One commit \`Review ${milestone}\` (\`; detail M<n>\` if you detailed one), a bullet body
   per file, the Opus trailer.
project/SPEC.md only to apply a decision the author already took. Source code: trivial fixes only,
with the full checks passing. What needs the author goes to STATUS with options and an
interim; the plan must not depend on it.
Output: verdict, commit, next ("implement" if tasks can start; "design" if the next
milestone starts with a design task; "plan_next" if nothing is planned beyond the fixes;
"stop_for_author" if nothing can proceed without the author), summary, author_decisions
(only those needing the author, one line each).`
}

function designPrompt(milestone, task) {
  return `You are the designer for xoxo task ${task} (milestone ${milestone}), a design task:
no code.
${COMMON}
Read the task's text in project/TASKS.md, project/SPEC.md, project/ARCHITECTURE.md (§7-§9, §11-§13, §17, §20),
XONSH.md, project/INTENT.md, earlier design notes in project/NOTES/ (for format), and the code it
touches. Probe today's behaviour with \`uv run xoxo --dump tokens -c …\` and real runs.
Write project/NOTES/<today's date>_<topic>-design.md: examples; each question with options,
consequences and a recommendation (closest to Python, then Coconut/xonsh, unless the
shell side argues otherwise); SPEC text; ARCHITECTURE changes; §17 rows; which part is
safe to build before the author answers; the implementation tasks in project/TASKS.md format.
Then fold it in: project/SPEC.md (allowed here: tag each new rule with its decision number; mark
interims; leave what needs the author at today's behaviour or as an error), project/ARCHITECTURE.md,
project/TASKS.md (detailed tasks, the task ticked; a task that only applies after an author answer
is marked "only if …"), project/STATUS.md (decisions for the author, resume point). One commit
\`${task}: <title>\` with a bullet body per file and the Opus trailer.
Output: commit, safe_to_build, summary, author_decisions.`
}

function directionPrompt(milestone, backlog) {
  return `You set the direction of xoxo after milestone ${milestone}: nothing further is
planned. Decide whether a clear, worthwhile next milestone exists; if so, plan it.
${COMMON}${goalText()}
Inputs: project/INTENT.md (the author's aims); the author's post-MVP priorities, in order
(syntax highlighting: done in M8; jedi completion: done in M8; Coconut-like one-line
nested blocks: M9; then polish); project/STATUS.md (open items, decisions); ARCHITECTURE
§18/§20 ("later"); XONSH.md; README; and a hands-on session with the shell (agent-tui,
temp HOME) to find what an everyday user trips on.
Polish backlog known to the orchestrator: ${backlog || '(none)'}
Prefer what makes the shell better to use daily over new language features. A language
change (SPEC) needs a design task and author decisions: plan one only if the author asked
for it. What needs the author's taste, answers or environment is not a clear direction.
If what remains is mostly waiting on the author, or marginal, answer
"no_clear_direction" and say why: that is a good answer.
If planned: the next milestone in project/TASKS.md (table row with exit criteria, checklist,
tasks in the usual format and depth, last task end to end), the ARCHITECTURE
sections it rests on, project/STATUS.md (resume point); one commit \`Plan M<n>\` with the
Opus trailer.
Output: decision, commit (if planned), summary.`
}

// ----------------------------------------------------------------- loop

const history = []
let reports = A.priorReports ? [A.priorReports] : []
let arbitrations = A.priorArbitrations ? [A.priorArbitrations] : []
let reviews = 0
let firstInstruction = A.firstInstruction || ''

function stop(reason, more) {
  log(`stop: ${reason}`)
  return Object.assign({ stopped: reason, reviews, history }, more || {})
}

// After every session that may have run things: tree, leftovers, the real home.
async function hygiene(after) {
  phase('Hygiene')
  const h = await agent(HYGIENE_PROMPT, {
    label: `hygiene after ${after}`, phase: 'Hygiene', schema: HYGIENE_SCHEMA,
    model: 'haiku', effort: 'low', agentType: GP,
  })
  if (!h) return
  history.push({ step: 'hygiene', after, tree: h.tree, killed: h.killed, real_home: h.real_home })
  if (h.tree !== 'clean') log(`tree not clean after ${after}: ${h.tree}`)
  if (h.real_home.length) log(`real home changed (last 3 h) after ${after}: ${h.real_home.length} entries`)
}

for (let round = 0; round < 60; round++) {
  phase('Plan')
  const plan = await agent(planPrompt(history), {
    label: `plan #${round}`, phase: 'Plan', schema: PLAN_SCHEMA,
    model: 'sonnet', effort: 'low', agentType: GP,
  })
  if (!plan) return stop('agent unavailable (plan)')
  history.push({ step: 'plan', milestone: plan.milestone, state: plan.state, batches: plan.batches, reason: plan.reason })
  log(`${plan.milestone}: ${plan.state}${plan.batches.length ? ' ' + JSON.stringify(plan.batches) : ''}`)

  if (plan.state === 'done') return stop(GOAL ? `goal reached or next step outside it: ${plan.reason}` : 'nothing left to do')

  if (plan.state === 'implement') {
    if (!plan.batches.length) return stop('planner gave no batch', { plan })
    for (const batch of plan.batches) {
      let extra = firstInstruction
      firstInstruction = ''
      let finished = false
      for (let attempt = 0; attempt < 3 && !finished; attempt++) {
        phase('Implement')
        const r = await agent(implPrompt(plan.milestone, batch, extra), {
          label: `impl ${batch.join('+')}${attempt ? ' (again)' : ''}`,
          phase: 'Implement', schema: IMPL_SCHEMA, model: 'sonnet', agentType: GP,
        })
        if (!r) return stop('agent unavailable (implement)', { batch })
        history.push({ step: 'implement', batch, status: r.status, commits: r.commits })
        reports.push(`[${batch.join(', ')}] ${r.status}; commits: ${r.commits.join('; ')}\n${r.report}`)
        if (r.status === 'done') { finished = true; break }
        if (r.status === 'failed' || !r.blocker) return stop('implementer failed', { batch, report: r.report })

        phase('Arbitrate')
        const a = await agent(arbiterPrompt(plan.milestone, r), {
          label: `arbitrate ${r.blocker.task}`, phase: 'Arbitrate', schema: ARBITER_SCHEMA,
          model: 'opus', agentType: GP,
        })
        if (!a) return stop('agent unavailable (arbitrate)', { blocker: r.blocker })
        history.push({ step: 'arbitrate', task: r.blocker.task, decision: a.decision, recorded: a.recorded })
        arbitrations.push(`${r.blocker.task}: ${r.blocker.problem}\n-> ${a.decision}: ${a.instruction} (${a.recorded})`)
        if (a.decision === 'stop_for_author') return stop('a decision needs the author', { blocker: r.blocker, arbiter: a })
        extra = `the arbiter answered your earlier stop on ${r.blocker.task}: ${a.instruction}`
      }
      if (!finished) return stop('still blocked after two arbitrations', { batch })

      await hygiene(batch.join('+'))
    }
    continue
  }

  if (plan.state === 'review') {
    phase('Review')
    const rv = await agent(reviewPrompt(plan.milestone, reports, arbitrations), {
      label: `review ${plan.milestone}`, phase: 'Review', schema: REVIEW_SCHEMA,
      model: 'opus', agentType: GP,
    })
    if (!rv) return stop('agent unavailable (review)')
    history.push({ step: 'review', milestone: plan.milestone, verdict: rv.verdict, commit: rv.commit, next: rv.next, summary: rv.summary, author: rv.author_decisions })
    await hygiene(`review ${plan.milestone}`)
    reports = []
    arbitrations = []
    reviews++
    if (rv.next === 'stop_for_author') return stop('the review needs the author', { review: rv })
    if (reviews >= MAX_MILESTONES) return stop(`milestone cap (${MAX_MILESTONES} reviews)`, { review: rv })
    continue
  }

  if (plan.state === 'design') {
    phase('Design')
    const d = await agent(designPrompt(plan.milestone, plan.design_task || '(the next design task)'), {
      label: `design ${plan.design_task || plan.milestone}`, phase: 'Design', schema: DESIGN_SCHEMA,
      model: 'opus', agentType: GP,
    })
    if (!d) return stop('agent unavailable (design)')
    history.push({ step: 'design', task: plan.design_task, commit: d.commit, safe: d.safe_to_build, summary: d.summary, author: d.author_decisions })
    await hygiene(`design ${plan.design_task || plan.milestone}`)
    if (!d.safe_to_build) return stop('the design waits for the author', { design: d })
    continue
  }

  if (plan.state === 'plan_next') {
    phase('Direction')
    const dn = await agent(directionPrompt(plan.milestone, A.backlog), {
      label: `direction after ${plan.milestone}`, phase: 'Direction', schema: DIRECTION_SCHEMA,
      model: 'opus', agentType: GP,
    })
    if (!dn) return stop('agent unavailable (direction)')
    history.push({ step: 'direction', decision: dn.decision, commit: dn.commit, summary: dn.summary })
    await hygiene(`direction after ${plan.milestone}`)
    if (dn.decision === 'no_clear_direction') return stop('no clear direction', { direction: dn })
    continue
  }

  return stop(`unknown planner state ${plan.state}`)
}
return stop('round cap reached')
