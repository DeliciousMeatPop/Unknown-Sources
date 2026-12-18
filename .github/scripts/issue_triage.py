#!/usr/bin/env python3
"""Checks bug reports for a debug report, reads it, labels the issue and comments.

Run by .github/workflows/issue-triage.yml. Only issues filed with the bug report
template (they have a "### Debug report" section) are touched, and never ones
opened by the owner or a collaborator.

  issue_triage.py event            the issue or comment in $GITHUB_EVENT_PATH
  issue_triage.py sweep            close bug reports left in needs-logs too long
  issue_triage.py check NUMBER...  print what it would do for these issues; changes nothing

A debug report is found as:
- a PrivateBin link from the app (https://privatebin.etisbew.website/?ID#KEY), decrypted
  here the same way PrivateBin's page does it (format v2: AES-256-GCM, PBKDF2-SHA256,
  raw deflate; src/common/privatebin.cpp is the app's side);
- a dpaste.com link (builds before PrivateBin);
- a report file attached to the issue (github.com/user-attachments/files/...).
Only the reporter's own text (the issue and their comments) is searched.

Environment: GITHUB_TOKEN, GITHUB_REPOSITORY; NEEDS_LOGS_DAYS (default 3).
Needs the `cryptography` package for PrivateBin links.
"""

from __future__ import annotations

import base64
import datetime as dt
import json
import os
import re
import sys
import urllib.error
import urllib.parse
import urllib.request
import zlib

API = "https://api.github.com"
PRIVATEBIN_HOST = "privatebin.etisbew.website"
REPORT_LIMIT = 4 * 1024 * 1024  # bytes read from any report source
MARKER = "<!-- issue-triage -->"
CLOSE_MARKER = "<!-- issue-triage:closed -->"
UPSTREAM_ISSUES = "https://github.com/Villagers654/Venture/issues"

# name -> (color, description)
LABELS = {
    "needs-logs": ("d93f0b", "No readable debug report yet; closed automatically after a few days"),
    "dev-identity": ("5319e7", "Happened with dev identity on: a fork issue"),
    "likely-upstream": ("fbca04", "Dev identity was off: probably an upstream Venture issue"),
    "needs-update": ("c5def5", "Reported on an older version than the latest release"),
}
OWN_LABELS = set(LABELS)

PRIVATEBIN_RE = re.compile(
    r"https://" + re.escape(PRIVATEBIN_HOST) + r"/?\?([0-9a-fA-F]{16})#([1-9A-HJ-NP-Za-km-z]{20,64})")
DPASTE_RE = re.compile(r"https://dpaste\.com/([A-Za-z0-9]{4,16})(?:\.txt)?\b")
ATTACHMENT_RE = re.compile(
    r"https://github\.com/user-attachments/files/(\d+)/([A-Za-z0-9._-]+\.(?:txt|log))")


# --- GitHub -----------------------------------------------------------------------------------

class GitHub:
    def __init__(self, repo: str, token: str | None, dry_run: bool = False):
        self.repo, self.token, self.dry_run = repo, token, dry_run

    def call(self, method: str, path: str, body: dict | None = None):
        if self.dry_run and method != "GET":
            print(f"  [dry run] {method} {path} {json.dumps(body)[:300] if body else ''}")
            return None
        url = path if path.startswith("https://") else f"{API}/repos/{self.repo}/{path}"
        data = json.dumps(body).encode() if body is not None else None
        request = urllib.request.Request(url, data=data, method=method, headers={
            "Accept": "application/vnd.github+json",
            "X-GitHub-Api-Version": "2022-11-28",
            "User-Agent": "unknown-sources-issue-triage",
            **({"Authorization": f"Bearer {self.token}"} if self.token else {}),
            **({"Content-Type": "application/json"} if data else {}),
        })
        with urllib.request.urlopen(request, timeout=30) as response:
            text = response.read()
        return json.loads(text) if text else None

    def pages(self, path: str):
        sep = "&" if "?" in path else "?"
        for page in range(1, 50):
            items = self.call("GET", f"{path}{sep}per_page=100&page={page}") or []
            yield from items
            if len(items) < 100:
                return


# --- Reading reports --------------------------------------------------------------------------

B58 = "123456789ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz"


def base58_decode(text: str) -> bytes:
    number = 0
    for c in text:
        number = number * 58 + B58.index(c)
    body = number.to_bytes((number.bit_length() + 7) // 8, "big") if number else b""
    return b"\0" * (len(text) - len(text.lstrip("1"))) + body


def privatebin_decrypt(paste: dict, fragment: str) -> str:
    """The inverse of the app's privatebin::encrypt (src/common/privatebin.cpp)."""
    from cryptography.hazmat.primitives import hashes
    from cryptography.hazmat.primitives.ciphers.aead import AESGCM
    from cryptography.hazmat.primitives.kdf.pbkdf2 import PBKDF2HMAC

    adata = paste["adata"]
    nonce_b64, salt_b64, iterations, key_bits, tag_bits, algo, mode, compression = adata[0]
    if (paste.get("v") != 2 or (algo, mode, compression) != ("aes", "gcm", "zlib")
            or key_bits != 256 or tag_bits != 128 or not 1 <= iterations <= 1_000_000):
        raise ValueError("unsupported paste format")
    key = PBKDF2HMAC(algorithm=hashes.SHA256(), length=32, salt=base64.b64decode(salt_b64),
                     iterations=iterations).derive(base58_decode(fragment))
    aad = json.dumps(adata, separators=(",", ":"), ensure_ascii=False).encode()
    packed = AESGCM(key).decrypt(base64.b64decode(nonce_b64), base64.b64decode(paste["ct"]), aad)
    inflater = zlib.decompressobj(-15)
    plain = inflater.decompress(packed, REPORT_LIMIT)
    return json.loads(plain)["paste"]


def http_get(url: str, headers: dict | None = None) -> bytes:
    request = urllib.request.Request(url, headers={"User-Agent": "unknown-sources-issue-triage", **(headers or {})})
    with urllib.request.urlopen(request, timeout=30) as response:
        return response.read(REPORT_LIMIT + 1)[:REPORT_LIMIT]


def fetch_report(text: str) -> tuple[str | None, str | None, list[str]]:
    """The first readable report linked or attached in `text`: (report, link, problems)."""
    problems: list[str] = []
    for m in PRIVATEBIN_RE.finditer(text):
        link = m.group(0)
        try:
            reply = json.loads(http_get(f"https://{PRIVATEBIN_HOST}/?{m.group(1)}",
                                        {"X-Requested-With": "JSONHttpRequest"}))
            if reply.get("status") != 0:
                problems.append(f"the PrivateBin link has expired or was deleted ({link.split('#')[0]})")
                continue
            return privatebin_decrypt(reply, m.group(2)), link, problems
        except Exception as e:  # expired, wrong key, network
            problems.append(f"the PrivateBin link could not be read ({type(e).__name__})")
    for m in DPASTE_RE.finditer(text):
        try:
            return http_get(f"https://dpaste.com/{m.group(1)}.txt").decode("utf-8", "replace"), m.group(0), problems
        except Exception as e:
            problems.append(f"the dpaste link could not be read ({type(e).__name__})")
    for m in ATTACHMENT_RE.finditer(text):
        # A report file attached instead of uploaded; plain logs are not a report.
        try:
            body = http_get(m.group(0)).decode("utf-8", "replace")
        except Exception as e:
            problems.append(f"the attached file {m.group(2)} could not be read ({type(e).__name__})")
            continue
        if is_report(body):
            return body, m.group(0), problems
    return None, None, problems


def is_report(text: str) -> bool:
    first = text.lstrip("\ufeff").split("\n", 1)[0].strip()
    return first in ("Unknown Sources debug report", "Venture debug report")


def section(report: str, name: str) -> str:
    m = re.search(r"^=== " + re.escape(name) + r" ===\n(.*?)(?=^=== |\Z)", report, re.S | re.M)
    return m.group(1).strip() if m else ""


def parse_report(report: str) -> dict:
    head = report[:4000]
    field = lambda pattern: (m.group(1).strip() if (m := re.search(pattern, head, re.M)) else None)
    dev = None
    game = field(r"^Game: (.+)$") or ""
    package = (m.group(1) if (m := re.search(r"\(([\w.]+)\)$", game)) else game).strip()
    # The runtime writes this line for the game's own run; launcher.log can name other games' launches.
    if package and f"DEV IDENTITY active for {package}:" in report:
        dev = True
    elif (line := field(r"^Dev identity: (on|off)$")) is not None:
        dev = line == "on"
    elif re.search(r"^=== runtime-[^\n]*\.log \(", report, re.M):
        dev = False  # a run was logged and it never said dev identity was active
    steps = [s[2:].strip() for s in section(report, "Next steps").splitlines() if s.startswith("- ")]
    return {
        "version": field(r"^(?:Unknown Sources|Venture): (\S+)$"),
        "game": field(r"^Game: (.+)$"),
        "result": field(r"^Result: (.+)$"),
        "dev": dev,
        "cause": section(report, "Likely cause"),
        "steps": steps,
    }


def form_answer(body: str, heading: str) -> str | None:
    m = re.search(r"^### " + re.escape(heading) + r"\s*\n+(.*?)(?=^### |\Z)", body or "", re.S | re.M)
    if not m:
        return None
    answer = m.group(1).strip()
    return None if answer in ("", "_No response_") else answer


def version_tuple(v: str | None):
    if not v:
        return None
    parts = re.findall(r"\d+", v.split("-")[0])
    return tuple(int(p) for p in parts) if parts else None


# --- Deciding ---------------------------------------------------------------------------------

def is_bug_report(issue: dict) -> bool:
    return ("pull_request" not in issue and "### Debug report" in (issue.get("body") or "")
            and issue.get("author_association") not in ("OWNER", "MEMBER", "COLLABORATOR"))


def reporter_text(gh: GitHub, issue: dict) -> str:
    parts = [issue.get("body") or ""]
    if issue.get("comments"):
        author = issue["user"]["login"]
        parts += [c.get("body") or "" for c in gh.pages(f"issues/{issue['number']}/comments")
                  if c["user"]["login"] == author]
    return "\n".join(parts)


def oneline(text: str, limit: int = 600) -> str:
    text = " ".join(text.split())
    return text if len(text) <= limit else text[:limit - 3].rstrip() + "..."


def plan(issue: dict, report: str | None, link: str | None, problems: list[str], latest: str | None):
    """(labels to have among OWN_LABELS, comment markdown)."""
    if report is None:
        why = ("I couldn't read the debug report: " + "; ".join(problems) + "."
               if problems else "I couldn't find a debug report in this issue.")
        comment = "\n".join([
            MARKER,
            f"**Automatic check:** {why}",
            "",
            "Every bug report needs one, so the problem can be seen instead of guessed. To make one:",
            "",
            "1. Make the problem happen again.",
            "2. Click **Report issue** on the game's error, or go to **Settings › Troubleshooting › Upload debug report**.",
            "3. Copy the link it gives you and paste it into this issue, by editing it or in a new comment.",
            "",
            "If the upload fails, use **Show file** and attach the report file here instead.",
            "",
            f"Bug reports without a readable debug report are closed after {needs_logs_days()} days. "
            "Adding one later reopens the check.",
        ])
        return {"needs-logs"}, comment

    info = parse_report(report)
    labels: set[str] = set()
    form = form_answer(issue.get("body") or "", "Was the dev identity on for this game?")
    said_on = form.startswith("Yes") if form else None
    lines = [MARKER, f"**Automatic check of the [debug report]({link})**", ""]
    lines.append("| | |")
    lines.append("|---|---|")
    if info["game"]:
        lines.append(f"| Game | {oneline(info['game'], 120)} |")
    outdated = False
    if info["version"]:
        mine, newest = version_tuple(info["version"]), version_tuple(latest)
        outdated = bool(mine and newest and mine < newest)
        note = f" (latest is {latest})" if outdated else ""
        lines.append(f"| Version | {info['version']}{note} |")
    if info["result"]:
        lines.append(f"| Last run | {oneline(info['result'], 200)} |")
    dev_text = {True: "on", False: "off", None: "not shown in the report"}[info["dev"]]
    lines.append(f"| Dev identity | {dev_text} |")
    lines.append("")
    if info["cause"]:
        lines += [f"**Likely cause (from the report):** {oneline(info['cause'])}", ""]
    if info["steps"]:
        lines += ["**Suggested next steps:**", *[f"- {oneline(s, 300)}" for s in info["steps"]], ""]

    if info["dev"] is True:
        labels.add("dev-identity")
    elif info["dev"] is False:
        labels.add("likely-upstream")
        mismatch = " The form says it was on, but the report shows it was off." if said_on else ""
        lines += [
            f"**Dev identity was off for this run.**{mismatch} Problems without dev identity are almost always "
            f"upstream Venture problems and belong at {UPSTREAM_ISSUES}. If you meant to use dev identity, open the "
            "game's **more** menu, choose **Use dev identity**, try again and post a new debug report here.",
            "",
        ]
    if outdated:
        labels.add("needs-update")
        lines += [f"**This is an older version.** Please update to {latest}, try again and post a new debug "
                  "report if it still happens.", ""]
    lines.append("<sub>This comment is updated automatically when the issue or your comments change.</sub>")
    return labels, "\n".join(lines)


def needs_logs_days() -> int:
    try:
        return max(1, int(os.environ.get("NEEDS_LOGS_DAYS", "3")))
    except ValueError:
        return 3


# --- Acting -----------------------------------------------------------------------------------

def ensure_labels(gh: GitHub):
    have = {l["name"] for l in gh.pages("labels")}
    for name, (color, description) in LABELS.items():
        if name not in have:
            gh.call("POST", "labels", {"name": name, "color": color, "description": description})


def triage(gh: GitHub, issue: dict, latest: str | None):
    number = issue["number"]
    if not is_bug_report(issue):
        print(f"#{number}: not a bug report from the template, or opened by a maintainer; skipped")
        return
    report, link, problems = fetch_report(reporter_text(gh, issue))
    if report is not None and not is_report(report):
        report, problems = None, problems + ["the link does not hold an Unknown Sources debug report"]
    want, comment = plan(issue, report, link, problems, latest)
    have = {l["name"] for l in issue.get("labels", [])} & OWN_LABELS
    print(f"#{number}: report={'yes' if report else 'no'} labels {sorted(have)} -> {sorted(want)}")
    if gh.dry_run:
        print(comment)
    if want - have:
        gh.call("POST", f"issues/{number}/labels", {"labels": sorted(want - have)})
    for name in have - want:
        gh.call("DELETE", f"issues/{number}/labels/{urllib.parse.quote(name)}")
    mine = next((c for c in gh.pages(f"issues/{number}/comments")
                 if MARKER in (c.get("body") or "") and c["user"]["type"] == "Bot"), None)
    if mine is None:
        gh.call("POST", f"issues/{number}/comments", {"body": comment})
    elif mine["body"] != comment:
        gh.call("PATCH", f"issues/comments/{mine['id']}", {"body": comment})


def latest_release(gh: GitHub) -> str | None:
    try:
        tag = (gh.call("GET", "releases/latest") or {}).get("tag_name")
        return tag[1:] if tag and tag.startswith("v") else tag
    except urllib.error.HTTPError:
        return None


def labeled_at(gh: GitHub, number: int, label: str) -> dt.datetime | None:
    when = None
    for e in gh.pages(f"issues/{number}/events"):
        if e.get("event") == "labeled" and (e.get("label") or {}).get("name") == label:
            when = dt.datetime.fromisoformat(e["created_at"].replace("Z", "+00:00"))
    return when


def sweep(gh: GitHub):
    days = needs_logs_days()
    now = dt.datetime.now(dt.timezone.utc)
    for issue in gh.pages("issues?state=open&labels=needs-logs"):
        number = issue["number"]
        if not is_bug_report(issue):
            continue
        since = labeled_at(gh, number, "needs-logs")
        if not since or now - since < dt.timedelta(days=days):
            continue
        # Look once more: a report added without an event that ran the check.
        report, _, _ = fetch_report(reporter_text(gh, issue))
        if report is not None and is_report(report):
            triage(gh, issue, latest_release(gh))
            continue
        print(f"#{number}: no debug report after {days} days; closing")
        gh.call("POST", f"issues/{number}/comments", {"body": "\n".join([
            CLOSE_MARKER,
            f"Closed automatically: no readable debug report was added within {days} days.",
            "",
            "Add the debug report link (or attach the report file) and reopen this issue, or open a new one "
            "with the report, and it will be checked again.",
        ])})
        gh.call("PATCH", f"issues/{number}", {"state": "closed", "state_reason": "not_planned"})


def main(argv: list[str]) -> int:
    repo = os.environ.get("GITHUB_REPOSITORY", "DeliciousMeatPop/Unknown-Sources")
    token = os.environ.get("GITHUB_TOKEN")
    command = argv[1] if len(argv) > 1 else ""
    if command == "check":
        gh = GitHub(repo, token, dry_run=True)
        latest = latest_release(gh)
        for number in argv[2:]:
            triage(gh, gh.call("GET", f"issues/{int(number)}"), latest)
        return 0
    gh = GitHub(repo, token)
    if command == "sweep":
        ensure_labels(gh)
        sweep(gh)
        return 0
    if command == "event":
        event = json.load(open(os.environ["GITHUB_EVENT_PATH"], encoding="utf-8"))
        issue = event.get("issue")
        if not issue or issue.get("state") != "open":
            return 0
        # A comment only counts when the reporter wrote it (they may add the report there).
        if "comment" in event and event["comment"]["user"]["login"] != issue["user"]["login"]:
            return 0
        ensure_labels(gh)
        triage(gh, issue, latest_release(gh))
        return 0
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv))
