# agent-handoff

A fixed procedure for AI agents handing work to each other: a task sheet, a five-section handover report, review by a session that did not write the change, an acceptance checklist and one shared progress log. Plain files plus one small Python script, so it works across Claude Code, Codex, Antigravity, DeepSeek Harness and others.

The skill's instructions, templates and the status words in the progress log are written in Chinese. This README is the only English part.

[中文说明](README.zh-CN.md)

## Why

When you use several AIs at the same time, the failure points are predictable:

- You describe a job in conversation. The other side misunderstands, and afterwards there is no record of what was actually said.
- The doer finishes and replies "done." It does not say what decisions it made on its own, where it was unsure, or what it left out.
- The author of a change checks its own work, or the reviewer reads the doer's notes first and checks along those lines.
- Two AIs edit the same project at the same time and overwrite each other.

## How it works

| Item | Purpose |
|---|---|
| **Task sheet** (file) | What to do, why, what may be changed, what must not be touched, what counts as done, what to deliver. The only instruction to the doer is: "Read this task sheet and do what it says." |
| **Handover report** (file, five sections) | Files changed (改了哪些文件) / Tests run (跑了什么测试) / Decisions I made myself (我自己定的事) / Things I am not sure about (拿不准的地方) / Not done (没做的) |
| **Review** | Done by a session that has not touched this job. The reviewer reads only the task sheet and the actual changes, not the handover report. Results fall into three grades: must fix / should fix / no change needed. |
| **Acceptance checklist** | The dispatcher goes through each item, runs the tests again, and only then hands the result to you. |
| **Progress log** | A shared record. Before starting, check whether someone else is already working on this project. |

Rules that do not bend:

- The doer changes only what the task sheet allows. If it needs to change anything else, it stops and reports.
- When unsure, it writes "unsure." It does not guess.
- A session that has edited this job cannot review it.
- Review goes at most two rounds. If it still does not pass, the dispatcher asks you.
- Going live, publishing, or anything outward-facing waits for your approval.

**The light path for small jobs:** if the dispatcher estimates the entire change is roughly 50 lines or fewer and it does not fall into the categories that always require review (large code changes; deleting existing files or bulk overwrites/cleanups; changing permissions; touching something that is live or a shared tool), it can take the light path:

- Still required: check whether the project is occupied, keep a pre-change snapshot, record 开始 ("started") in the progress log, write a task sheet.
- Skipped: the doer does not write a separate handover report file; the five sections go in its final reply instead. No review is sent. The dispatcher reads the actual changes, runs the tests again, and if everything passes, records 完成 ("done") with a note explaining why review was skipped.
- If the doer's reply includes "Decisions I made myself," "Things I am not sure about," or "Not done," the dispatcher copies them to the end of the task sheet so they can be found later.
- If the job turns out not to be small (clearly over 50 lines, or it hits one of the must-review categories): save the doer's reply as a handover report file and go back to the full procedure for review.

**Read-only jobs:** research, reviews and other jobs that do not change any existing project files have a simpler path: they are not blocked by another job occupying the project, the task sheet is still written, the deliverable is the report itself, no five-section handover report is needed, and no review is sent.

The full specification is in [reference/spec.md](reference/spec.md), including what to do when things go wrong (the doer runs out of quota mid-way, edits files outside the allowed scope, the task sheet needs to change mid-job, etc.).

## Test results

2026-12-03, DeepSeek Harness one-shot mode, model deepseek-flash.

Job: add one parameter to a 34-line word-frequency script, fix two issues, add two tests. Three spots were designed to cause trouble (two requirements that contradict each other, one requirement with no stated standard, one edge case). The same job was run twelve times.

Group 1: the model acts as the doer; both sides receive the same amount of information.

| | Runs | Avg. time | Correct | Avg. lines after edit | Added unrequested features |
|---|---|---|---|---|---|
| Given a task sheet | 3 | 43 s | 3 | ~50 | 0 |
| Given one plain paragraph | 3 | 46 s | 3 | ~80 | 2 |

Group 2: the model acts as the dispatcher, hands the job to its own subagent, then accepts the result.

| | Runs | Time | Correct | Avg. lines after edit | Added unrequested features | Records left |
|---|---|---|---|---|---|---|
| Skill not installed | 2 | 132, 188 s | 2 | ~100 | 2 | None |
| Installed, full procedure | 2 | 155, 407 s | 2 | ~50 | 0 | Task sheet, handover report, pre-change snapshot, progress log |
| Installed, light path | 2 | 170, 102 s | 2 | ~50 | 0 | Task sheet, progress log |

The 407 s run went through an extra round of review that could have been skipped. The light path for small jobs was added after seeing these numbers.

Conclusions:

- For small, clear jobs, this procedure does not make things faster. The full procedure is slower.
- The form of the task sheet matters little by itself. What matters is the information inside it: what may be changed, what must not be touched, what counts as done. When a plain paragraph includes all of that, correctness and time are the same.
- What it buys: changes are more contained, with no unrequested additions; decisions the doer made on its own are listed separately; and a task sheet plus a progress log remain for later reference.

Limitations of the test:

- Each group had only two or three runs, with one job and one model.
- Both sides got the job right every time, so "whether it saves rework when things go wrong" was not tested. Cases not tested: the dispatcher leaves out information, the model is weaker, someone else picks up a half-finished job, two AIs edit the same project at the same time.

## Install

```
git clone https://github.com/40n14/agent-handoff
```

Or download the ZIP from the repository page and extract it. Keep the folder name `agent-handoff`.

Place the whole folder in your AI's skill directory. If you use more than one AI, give each its own copy:

- Claude Code: `~/.claude/skills/agent-handoff/`
- Codex: `~/.codex/skills/agent-handoff/`
- DeepSeek Harness: `~/.dsh/skills/agent-handoff/` (it also reads `~/.agents/skills/agent-handoff/`)
- Any other AI that reads `SKILL.md`: put it in that AI's skill directory

For an AI that does not support skills: put the folder anywhere and tell it "Read `<path>/agent-handoff/SKILL.md` and follow it."

Requires Python 3.8 or above. No other dependencies.

DeepSeek Harness users can also install the skill as a plugin: [dsh-agent-handoff](https://github.com/40n14/dsh-agent-handoff).

## Usage

Tell your AI "Hand this job to so-and-so" or "Have another AI review this" and it will follow `SKILL.md`.

You can also run the progress script yourself (use `py` on Windows, `python3` elsewhere):

```
py scripts/handoff.py init
py scripts/handoff.py check "my project"
py scripts/handoff.py log "who" "my project" "开始" "what is being done"
py scripts/handoff.py archive
```

The status must be one of six Chinese words: 开始 (started), 待检查 (awaiting review), 完成 (done), 等用户定 (waiting for the user), 上线 (live), 中断 (stopped).

`init` creates the handoff folder and prints its path. Safe to run more than once. `check` tells you whether the project is occupied (`BUSY`), free (`FREE`) or has no record (`NEW`).

The handoff folder defaults to `~/.agents/handoff`. Inside it: `progress.md` (progress log), `tasks/` (task sheets that do not belong inside the project), `archive/` (old records). To use a different location, set the environment variable `AGENT_HANDOFF_HOME`. If several AIs should share one progress log, point them all to the same folder.

## Notes for each agent

See [reference/platforms.md](reference/platforms.md). The most important point: **some AIs can write to any file by default** (for example, DeepSeek Harness in windowed mode). Lock them to a single folder before handing them a job.

## Privacy

Everything stays on your machine. The script reads and writes only files inside the handoff folder and does not connect to the network. The task sheet and handover report are written by your AI; what they contain depends on what you ask it to write. The "what must not be touched" field in the task sheet can be used to mark paths that must not even be read.

## Limits

- This is a set of conventions, not an enforced system. If an AI ignores the procedure, the script cannot stop it. The only enforcement is each AI's own permission settings.
- "What may be changed" does not prevent reading. There is no way to tell whether a file has been read, so paths that must stay private should be locked through the AI's own permissions.
- The progress script uses a lock so that simultaneous writes do not overwrite each other. But if something edits the progress file directly, bypassing the script, the lock does not apply.
- Only tested on Windows so far.
- An earlier version of this procedure was used for real work among Claude Code, Codex and Antigravity.
- What this generic edition (including `handoff.py`) has been through: script tests; several cold-start trials with small models; live runs in DeepSeek Harness with deepseek-flash, two on 2026-12-02 and seven during the comparison on 2026-12-03 (three as doer with just a task sheet, four as dispatcher with the skill installed).
- All jobs were small edits of a few dozen lines. Large or long-running jobs have not been tried.
- The skill's instructions, templates and status words exist only in Chinese. English is limited to this README.

## Licence

MIT. See [LICENSE](LICENSE).
