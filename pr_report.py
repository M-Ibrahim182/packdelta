"""GitHub Actions adapter for Packdelta."""
import json
import os
import sys
from pathlib import Path
from urllib.request import Request, urlopen

sys.path.insert(0, str(Path(__file__).resolve().parent))
from packdelta import compare, scan

MARKER = "<!-- packdelta:report -->"


def report(result, limit):
    delta = result["delta"]
    lines = [MARKER, f"## Packdelta · {delta:+,} bytes",
             f"Before **{result['before']:,} B** → After **{result['after']:,} B**"]
    if limit is not None:
        status = "Exceeded" if delta > limit else "Passed"
        lines.append(f"\n**{status}** · Growth limit {limit:,} B")
    if result["rows"]:
        lines.extend(["", "Largest changes | Compressed bytes", "--- | ---:"])
        for row in result["rows"][:10]:
            name = repr(row["path"])[1:-1][:180]
            name = name.translate(str.maketrans("`|@", "ˋ¦＠"))
            lines.append(f"`{name}` | {row['delta']:+,}")
    else:
        lines.append("\nNo file size changes.")
    lines.append(f"\nArchive overhead {result['overhead']:+,} B")
    return "\n".join(lines)


def api(route, body=None, method="GET"):
    url = f"{os.environ['GITHUB_API_URL']}/repos/{os.environ['GITHUB_REPOSITORY']}/{route}"
    headers = {"Authorization": "Bearer " + os.environ["PD_TOKEN"],
               "Content-Type": "application/json"}
    payload = json.dumps({"body": body}).encode() if body else None
    with urlopen(Request(url, payload, headers, method=method), timeout=30) as response:
        return json.load(response)


def upsert(number, body):
    route = f"issues/{number}/comments"
    page = 1
    while True:
        comments = api(f"{route}?per_page=100&page={page}")
        for comment in comments:
            if (comment["user"]["login"] == "github-actions[bot]"
                    and (comment["body"] or "").startswith(MARKER)):
                return api(f"issues/comments/{comment['id']}", body, "PATCH")
        if len(comments) < 100:
            return api(route, body, "POST")
        page += 1


def main():
    env = os.environ
    result = compare(scan(Path(env["PD_BEFORE"])), scan(Path(env["PD_AFTER"])))
    limit = int(env["PD_LIMIT"]) if env.get("PD_LIMIT") else None
    body = report(result, limit)
    with open(env["GITHUB_STEP_SUMMARY"], "a", encoding="utf8") as out:
        print(body, file=out)
    with open(env["GITHUB_OUTPUT"], "a", encoding="utf8") as out:
        print(f"delta={result['delta']}", file=out)
    if env["GITHUB_EVENT_NAME"] == "pull_request" and env["PD_COMMENT"].lower() == "true":
        event = json.loads(Path(env["GITHUB_EVENT_PATH"]).read_text(encoding="utf8"))
        pr = event["pull_request"]
        if (pr["head"]["repo"] or {}).get("full_name") == env["GITHUB_REPOSITORY"] and (
                pr["user"]["login"] != "dependabot[bot]"):
            upsert(event["number"], body)
    return int(limit is not None and result["delta"] > limit)


if __name__ == "__main__":
    sys.exit(main())
