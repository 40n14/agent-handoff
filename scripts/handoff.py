#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""agent-handoff: the shared progress log for AI agents that hand work to each other.

Python 3.8+, standard library only. Run it without arguments to see the commands.
"""
import contextlib
import glob
import os
import re
import shutil
import sys
import time

HOME = os.path.abspath(os.path.expanduser(
    os.environ.get("AGENT_HANDOFF_HOME") or os.path.join("~", ".agents", "handoff")))
PROGRESS = os.path.join(HOME, "progress.md")
ARCHIVE = os.path.join(HOME, "archive")
TASKS = os.path.join(HOME, "tasks")
LAST = os.path.join(HOME, "last-output.md")
LOCK = os.path.join(HOME, ".lock")

STATUSES = ["开始", "待检查", "完成", "等用户定", "上线", "中断"]
BUSY = {"开始", "待检查"}   # these two mean someone holds the project
LIMIT = 150                 # archive only when the log has more lines than this
KEEP = 80                   # lines left in progress.md after archiving
STALE_HOURS = 24            # a "开始" older than this with nothing after it: tell the user

DATE = re.compile(r"(\d{4}-\d{2})-\d{2} \d{2}:\d{2}")
HEAD = (
    "# 进度\n\n"
    "所有 AI 共用。只用 handoff.py log 追加，不要打开整份文件改。\n"
    "格式：`日期 时间 | 谁 | 项目 | 状态 | 一句话说明`\n"
    "状态只用：" + " / ".join(STATUSES) + "\n\n---\n\n"
)


def launcher():
    """A way to start Python that can be pasted into PowerShell, cmd and sh alike."""
    for name in (("py", "python") if os.name == "nt" else ("python3", "python")):
        if shutil.which(name):
            return name
    return sys.executable


ME = '%s "%s"' % (launcher(), os.path.abspath(__file__))
USAGE = """agent-handoff commands:
  init                                  create the handoff folder and the progress log; print where they are
  check "<project>"                     is someone working on this project?
  log "<who>" "<project>" "<status>" "<one line>"
                                        append one record. status is one of:
                                        %s
  archive                               move old records to archive/ (does nothing while the log is short)
The folder is %s (set AGENT_HANDOFF_HOME to change it).""" % (" / ".join(STATUSES), HOME)
NO_WRITE = """Cannot read or write a file in the handoff folder (%s: %s).
The handoff folder is %s
If you run in a sandbox that may write only inside your work folder, point the environment
variable AGENT_HANDOFF_HOME at a folder inside your work folder and run the command again.
Set it in every command:
  PowerShell:  $env:AGENT_HANDOFF_HOME = '<folder>'; <the command>
  sh:          AGENT_HANDOFF_HOME='<folder>' <the command>
Every agent that shares this progress log has to use the same folder."""


def say(text):
    """Print, and keep a UTF-8 copy: some agent terminals garble non-English output."""
    if os.path.isdir(HOME):
        try:
            with open(LAST, "w", encoding="utf-8", errors="surrogateescape") as f:
                f.write(text + "\n")
            text += "\n(If this looks garbled, read the UTF-8 copy: %s)" % LAST
        except OSError:
            pass    # a folder we may not write to: the text below still gets printed
    sys.stdout.reconfigure(errors="replace")
    print(text)


def fail(text):
    say(text)
    sys.exit(2)


def need_init():
    if not os.path.exists(PROGRESS):
        fail("No progress log yet. Run first:  %s init" % ME)


@contextlib.contextmanager
def locked():
    """One writer at a time. A lock left behind by a crashed run is dropped after a minute."""
    for _ in range(100):
        try:
            os.close(os.open(LOCK, os.O_CREAT | os.O_EXCL | os.O_WRONLY))
            break
        except FileExistsError:
            try:
                if time.time() - os.path.getmtime(LOCK) > 60:
                    os.remove(LOCK)
            except OSError:
                pass
            time.sleep(0.1)
    else:
        fail("The progress log is being written by someone else. Run the same command again.")
    try:
        yield
    finally:
        os.remove(LOCK)


def read_log():
    with open(PROGRESS, encoding="utf-8", errors="surrogateescape", newline="") as f:
        lines = f.read().splitlines()
    cut = next((i for i, l in enumerate(lines) if l.strip() == "---"), -1) + 1
    return lines[:cut], lines[cut:]


def write_text(path, text, mode="w"):
    with open(path, mode, encoding="utf-8", errors="surrogateescape", newline="\n") as f:
        f.write(text)


def clean(field):
    """One line, single spaces, and no "|" (it separates the fields)."""
    return " ".join(field.replace("|", "/").split())


def parse(line):
    m = DATE.match(line)
    parts = [p.strip() for p in line.split("|", 4)]
    if not m or len(parts) < 5:
        return None
    return {"time": m.group(0), "who": parts[1], "project": parts[2], "status": parts[3], "line": line}


def cmd_init():
    for d in (HOME, ARCHIVE, TASKS):
        os.makedirs(d, exist_ok=True)
    if not os.path.exists(PROGRESS):
        write_text(PROGRESS, HEAD)
    say("\n".join([
        "handoff folder : " + HOME,
        "progress log   : " + PROGRESS,
        "task sheets    : " + TASKS + "  (one folder per project: task sheets that should not live in the project, snapshots)",
        "archive        : " + ARCHIVE,
        "",
        "Before starting work on a project:",
        '  %s check "<project>"' % ME,
        "To record a step:",
        '  %s log "<who>" "<project>" "<status>" "<one line>"' % ME,
        "<status> is one of: " + " / ".join(STATUSES),
    ]))


def cmd_check(project):
    need_init()
    project = clean(project)
    _, body = read_log()
    # the latest record of every project name that contains the asked name
    latest = {}
    for r in map(parse, body):
        if r and project.lower() in r["project"].lower():
            latest[r["project"]] = r
    if not latest:
        note = ""
        if glob.glob(os.path.join(ARCHIVE, "2*.md")):
            note = "\nOlder records were moved to %s. Look there if this is not a new project." % ARCHIVE
        say("NEW: no record mentions \"%s\". Nobody holds it. You may start.%s" % (project, note))
        return
    # a name ending in "）" (e.g. "项目（审查）") is read-only work: it does not hold the project,
    # unless that read-only name itself is what was asked for
    def read_only(r):
        return r["project"].endswith("）") and not project.endswith("）")
    held = [r for r in latest.values() if r["status"] in BUSY and not read_only(r)]
    shown = "\n".join("  " + r["line"] + ("   (read-only work, does not hold the project)" if read_only(r) else "")
                      for r in latest.values())
    if not held:
        verdict = ("FREE: nobody holds it. You may start.\n"
                   "Read the records below first: they may describe unfinished work left behind.")
    else:
        verdict = ("BUSY: held by %s. Do not start. Ask the user.\n"
                   "(If you wrote that record yourself for this same job, it is yours: carry on.)"
                   % "; ".join("%s (\"%s\", %s)" % (r["who"], r["project"], r["status"]) for r in held))
        for r in held:
            age = (time.time() - time.mktime(time.strptime(r["time"], "%Y-%m-%d %H:%M"))) / 3600
            if age > STALE_HOURS:
                verdict += "\nThe record for \"%s\" is %d hours old with nothing after it. Tell the user that too." % (r["project"], age)
    say("%s\n\nLatest record of each project that mentions \"%s\":\n%s" % (verdict, project, shown))


def cmd_log(who, project, status, desc):
    need_init()
    for name, value in (("who", who), ("project", project)):
        if "|" in value:
            fail("The %s \"%s\" contains \"|\", which separates the fields. Write it without \"|\" "
                 "(for example with \"/\") and run the command again." % (name, value))
    if status not in STATUSES:
        fail("Unknown status \"%s\". The third argument must be one of: %s" % (status, " / ".join(STATUSES)))
    line = "%s | %s | %s | %s | %s" % (time.strftime("%Y-%m-%d %H:%M"), clean(who), clean(project), status, clean(desc))
    with locked():
        with open(PROGRESS, "rb") as f:
            data = f.read()
        write_text(PROGRESS, ("" if data.endswith(b"\n") else "\n") + line + "\n", mode="a")
    say("Recorded:\n  " + line)


def cmd_archive():
    need_init()
    with locked():
        head, body = read_log()
        if len(body) <= LIMIT:
            say("%d lines, not more than %d. Nothing to archive." % (len(body), LIMIT))
            return
        # cut at the start of a dated record, so undated continuation lines stay with their record
        cut = len(body) - KEEP
        while cut < len(body) and not DATE.match(body[cut]):
            cut += 1
        old, keep = body[:cut], body[cut:]

        latest = {}
        for i, l in enumerate(body):
            r = parse(l)
            if r:
                latest[r["project"]] = i

        stay, groups, month = [], {}, None
        for i, l in enumerate(old):
            m, r = DATE.match(l), parse(l)
            if m:
                month = m.group(1)
            if not l.strip():
                continue
            if month is None:
                stay.append(l)      # a note written above the first record: leave it
            elif r and r["status"] in BUSY and latest[r["project"]] == i:
                stay.append(l)      # still holds its project: `check` must keep finding it
            else:
                groups.setdefault(month, []).append(l)

        os.makedirs(ARCHIVE, exist_ok=True)
        shutil.copyfile(PROGRESS, os.path.join(ARCHIVE, "_before-last-archive.md"))
        # month files first, and only lines they do not hold yet: an interrupted run can simply be repeated
        moved = 0
        for month, ls in groups.items():
            path = os.path.join(ARCHIVE, month + ".md")
            have = set()
            if os.path.exists(path):
                with open(path, encoding="utf-8", errors="surrogateescape", newline="") as f:
                    have = set(f.read().splitlines())
            todo = [l for l in ls if l not in have]
            write_text(path, ("" if have else "# 进度归档 %s\n\n" % month) + "".join(l + "\n" for l in todo), mode="a")
            moved += len(todo)
        write_text(PROGRESS + ".tmp", "".join(l + "\n" for l in head + [""] + stay + keep))
        os.replace(PROGRESS + ".tmp", PROGRESS)
    say("Moved %d lines to %s. %d lines left in the progress log." % (moved, ARCHIVE, len(stay) + len(keep)))


def main():
    args = sys.argv[1:]
    table = {"init": (cmd_init, 0), "check": (cmd_check, 1), "log": (cmd_log, 4), "archive": (cmd_archive, 0)}
    if not args:
        say(USAGE)
        return
    if args[0] not in table:
        fail("Unknown command \"%s\".\n\n%s" % (args[0], USAGE))
    func, n = table[args[0]]
    if len(args) - 1 != n:
        fail("\"%s\" takes %d argument(s), you gave %d. Put each argument in double quotes.\n\n%s"
             % (args[0], n, len(args) - 1, USAGE))
    try:
        func(*args[1:])
    except OSError as e:
        fail(NO_WRITE % (type(e).__name__, e.filename or e, HOME))


if __name__ == "__main__":
    main()
