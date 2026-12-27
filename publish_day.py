"""Publish a reviewed patch on its assigned Pakistan date, or verify the remaining series."""
import hashlib
import json
import os
import subprocess
import sys
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent
OWNER = "M-Ibrahim182"
REPO = os.environ["GITHUB_REPOSITORY"]
WORKFLOW = ".github/workflows/scheduled-release.yml"
ZONE = timezone(timedelta(hours=5))
PLAN = json.loads((ROOT / "plan.json").read_text())
TODAY = datetime.now(ZONE).date()


def git(*args):
    return subprocess.check_output(["git", *args], text=True).strip()


def require(ok, message):
    if not ok:
        raise RuntimeError(message)


def tree():
    # The original queue predates the scheduling workflow. Exclude only that file.
    git("rm", "--quiet", "--cached", WORKFLOW)
    try:
        return git("write-tree")
    finally:
        git("restore", "--staged", "--", WORKFLOW)


def test(item):
    patch = ROOT / ("%02d.patch" % item["day"])
    require(hashlib.sha256(patch.read_bytes()).hexdigest() == item["sha256"], "Patch checksum mismatch")
    require(tree() == item["before"], "Unexpected base tree")
    git("apply", "--index", "--whitespace=nowarn", str(patch))
    require(tree() == item["after"], "Unexpected patched tree")
    print("Testing", item["day"], item["message"], flush=True)
    if item["repo"] == "packdelta":
        subprocess.run([sys.executable, "-m", "unittest", "discover", "-s", "tests"], check=True)
    else:
        subprocess.run(["npm", "test"], check=True)
        subprocess.run(["npm", "run", "build"], check=True)
    git("diff", "--exit-code", "--quiet")
    require(tree() == item["after"], "Tree changed during tests")


def output(key, value):
    with open(os.environ["GITHUB_OUTPUT"], "a") as out:
        print(key + "=" + value, file=out)


def main():
    require(os.environ["GITHUB_REF"] == "refs/heads/main", "Only main is supported")
    require(git("status", "--porcelain", "--untracked-files=no") == "", "Dirty checkout")
    for n, item in enumerate(PLAN):
        require(REPO == OWNER + "/" + item["repo"], "Wrong repository")
        require(item["date"] == str(date(2026,12,27) + timedelta(days=item["day"])), "Incorrect release date")
        if n:
            require(PLAN[n-1]["after"] == item["before"], "Broken patch chain")
    states = [PLAN[0]["before"]] + [item["after"] for item in PLAN]
    dry = os.environ["GITHUB_EVENT_NAME"] == "push" or os.getenv("VERIFY_ONLY") == "true"
    due = next((i for i,x in enumerate(PLAN) if x["date"] == str(TODAY)), None)
    if not dry and (due is None or datetime.now(ZONE).time().isoformat()[:5] < "12:30"):
        print("No scheduled change due")
        return
    base = tree()
    require(base in states, "Unexpected changes on main. Review the queue before resuming.")
    index = states.index(base)
    if dry:
        for item in PLAN[index:]:
            test(item)
        git("push", "--dry-run", "origin", "HEAD:refs/heads/main")
        print("Verified without publishing", len(PLAN)-index, "changes")
        return
    item = PLAN[due]
    marker = "Prepared on 2026-12-27. Scheduled publication %d/15." % item["day"]
    if index == due:
        test(item)
        require(datetime.now(ZONE).date() == TODAY, "Date rolled over")
        git("-c", "user.name=github-actions[bot]",
            "-c", "user.email=41898282+github-actions[bot]@users.noreply.github.com",
            "commit", "--author=Ibrahim Yousaf <M-Ibrahim182@users.noreply.github.com>",
            "-m", item["message"], "-m", marker)
        require(tree() == item["after"], "Unexpected commit contents")
        git("push", "origin", "HEAD:refs/heads/main")
    else:
        require(index == due+1 and marker in git("log","-1","--format=%B"), "Missing prerequisite or unexpected commit")
        print("Already published today. Rechecking attribution only.")
    sha = git("rev-parse", "HEAD")
    require(git("ls-remote", "origin", "refs/heads/main").split()[0] == sha, "Push verification failed")
    output("published", sha)
    if due == len(PLAN)-1:
        output("complete","true")


if __name__ == "__main__":
    main()
