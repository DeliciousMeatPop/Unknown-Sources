#!/usr/bin/env python3
"""Hides comments that try to get readers to run malware, until a maintainer reviews them.

Run by .github/workflows/issue-triage.yml for every new or edited comment on an issue or pull
request, and every new or edited issue. Bots answer new issues within seconds with a fake fix:
"open PowerShell and paste iex (irm ...)", a command that downloads a script and runs it. This
spots those commands (and the other usual ways of making someone run downloaded code), then:

- hides the comment (GitHub's "Hide" as spam; a maintainer can read it and Unhide it). If
  GitHub refuses, the comment's text is replaced with a notice instead; the original stays in
  the comment's edit history for review;
- labels the issue suspicious-comment;
- posts one warning on the issue, mentioning the repository owner so they are notified.

An issue's own text cannot be hidden, so a suspicious issue is only labelled and warned about.
Comments by the owner, members and collaborators are never touched.

  comment_guard.py event        the comment or issue in $GITHUB_EVENT_PATH
  comment_guard.py scan FILE    print why the text in FILE would be hidden; changes nothing

Environment: GITHUB_TOKEN, GITHUB_REPOSITORY.
"""

from __future__ import annotations

import json
import os
import re
import sys
import urllib.error
import urllib.parse
import urllib.request

API = "https://api.github.com"
LABEL = "suspicious-comment"
LABEL_COLOR = "b60205"
LABEL_DESCRIPTION = "A comment was hidden automatically: it asked readers to run downloaded code"
MARKER = "<!-- comment-guard -->"
MAINTAINERS = {"OWNER", "MEMBER", "COLLABORATOR"}

# Hosts a link to a program or archive may point at without being flagged: GitHub (releases,
# attachments) and the paste services the debug report uses.
TRUSTED_HOSTS = ("github.com", "githubusercontent.com", "privatebin.etisbew.website", "dpaste.com")
RISKY_FILES = r"exe|scr|bat|cmd|ps1|psm1|vbs|vbe|wsf|hta|msi|msix|lnk|jar|zip|rar|7z|iso|img"

RULES: list[tuple[str, re.Pattern[str]]] = [
    ("runs downloaded text as a PowerShell command",
     re.compile(r"\b(iex|invoke-expression)\b")),
    ("downloads something from the internet in PowerShell and saves or runs it",
     re.compile(r"\b(irm|iwr|invoke-restmethod|invoke-webrequest|start-bitstransfer|downloadstring|downloadfile|"
                r"downloaddata)\b[^\n]*(https?:|-outfile|start-process|\|\s*(iex|powershell|pwsh))")),
    ("downloads code with PowerShell's web client",
     re.compile(r"net\.webclient")),
    ("runs a hidden (encoded) PowerShell command",
     re.compile(r"\b(powershell|pwsh)(\.exe)?\b[^\n]*\s-(e|ec|en|enc|enco|encodedcommand)\s+[a-z0-9+/=]{16,}"
                r"|frombase64string")),
    ("downloads a script and runs it straight in a shell",
     re.compile(r"\b(curl|wget)\b[^\n]*\|\s*(sudo\s+)?(ba|z|da)?sh\b|\b(ba|z)?sh\s+<\(\s*(curl|wget)\b")),
    ("uses a built-in Windows tool to download and run code",
     re.compile(r"\bmshta(\.exe)?\s+[^\n]*https?:|\bcertutil(\.exe)?\b[^\n]*-urlcache|"
                r"\bbitsadmin(\.exe)?\b[^\n]*/transfer|\bregsvr32(\.exe)?\b[^\n]*/i:\s*https?:|"
                r"\brundll32(\.exe)?\b[^\n]*(https?:|javascript:)")),
    ("asks you to open the Windows Run box and paste a command into it",
     re.compile(r"(win(dows)?\s*(key)?\s*\+\s*r\b)(.|\n){0,300}(ctrl\s*\+\s*v|paste)|"
                r"(ctrl\s*\+\s*v|paste)(.|\n){0,300}(win(dows)?\s*(key)?\s*\+\s*r\b)")),
    ("builds a hidden command out of character codes",
     re.compile(r"(\[char\]\s*0?x?[0-9a-f]+[^\n]{0,12}){6,}")),
]
LINK_RE = re.compile(r"https?://([a-z0-9.-]+)(?::\d+)?(/[^\s)\]>\"']*)?")


def normalize(text: str) -> str:
    """Lower case, without the characters used to break up keywords ("i`e`x", "i^e^x",
    "'i'+'ex'"), so the rules see the command a shell would run."""
    text = text.lower()
    text = re.sub(r"[`^]", "", text)
    text = re.sub(r"[\"']\s*\+\s*[\"']", "", text)  # 'i'+'ex' -> iex
    return text


def risky_links(text: str) -> list[str]:
    found = []
    for host, path in LINK_RE.findall(text.lower()):
        host = host.rstrip(".")
        if any(host == h or host.endswith("." + h) for h in TRUSTED_HOSTS):
            continue
        file = urllib.parse.unquote((path or "").split("?")[0].split("#")[0])
        if re.search(r"\.(" + RISKY_FILES + r")$", file):
            found.append(host)
    return found


def reasons(text: str | None) -> list[str]:
    """Why this text looks like an attempt to make the reader run downloaded code; empty if it does not."""
    if not text:
        return []
    flat = normalize(text)
    out = [why for why, rule in RULES if rule.search(flat)]
    if hosts := risky_links(text):
        out.append("links to a program or archive outside GitHub (" + ", ".join(sorted(set(hosts))) + ")")
    return out


# --- GitHub -----------------------------------------------------------------------------------

class GitHub:
    def __init__(self, repo: str, token: str | None):
        self.repo, self.token = repo, token

    def call(self, method: str, path: str, body: dict | None = None):
        url = path if path.startswith("https://") else f"{API}/repos/{self.repo}/{path}"
        data = json.dumps(body).encode() if body is not None else None
        request = urllib.request.Request(url, data=data, method=method, headers={
            "Accept": "application/vnd.github+json",
            "X-GitHub-Api-Version": "2022-11-28",
            "User-Agent": "unknown-sources-comment-guard",
            **({"Authorization": f"Bearer {self.token}"} if self.token else {}),
            **({"Content-Type": "application/json"} if data else {}),
        })
        with urllib.request.urlopen(request, timeout=30) as response:
            text = response.read()
        return json.loads(text) if text else None

    def hide(self, node_id: str) -> bool:
        """GitHub's "Hide" (minimize) as spam. Only the GraphQL API offers it."""
        query = ("mutation($id: ID!) { minimizeComment(input: {subjectId: $id, classifier: SPAM}) "
                 "{ minimizedComment { isMinimized } } }")
        try:
            result = self.call("POST", f"{API}/graphql", {"query": query, "variables": {"id": node_id}}) or {}
        except urllib.error.HTTPError as error:
            print(f"hiding refused: HTTP {error.code}")
            return False
        if result.get("errors"):
            print(f"hiding refused: {result['errors'][0].get('message')}")
            return False
        return bool(((result.get("data") or {}).get("minimizeComment") or {}).get("minimizedComment", {})
                    .get("isMinimized"))


def notice(why: list[str]) -> str:
    return "\n".join([
        MARKER,
        "**This comment was hidden automatically, pending review by the maintainer.**",
        "",
        "It looked like an attempt to make readers run code downloaded from the internet:",
        *[f"- {w}" for w in why],
    ])


def warning(owner: str, what: str, why: list[str]) -> str:
    return "\n".join([
        MARKER,
        f"⚠️ **Do not run commands or download files from comments here.** {what} was flagged because it",
        "looked like an attempt to make readers run code from the internet:",
        *[f"- {w}" for w in why],
        "",
        "Fake \"fixes\" like this install malware. Real fixes come from the maintainer or a new release of "
        "Unknown Sources, never from a script you paste into PowerShell, the Run box or a terminal.",
        "If you already ran it: disconnect from the internet, run a full Microsoft Defender Offline scan, "
        "and change your passwords from a different device.",
        "",
        f"@{owner} please review.",
    ])


def label(gh: GitHub, number: int):
    try:
        gh.call("POST", "labels", {"name": LABEL, "color": LABEL_COLOR, "description": LABEL_DESCRIPTION})
    except urllib.error.HTTPError as error:
        if error.code != 422:  # 422: it exists
            raise
    gh.call("POST", f"issues/{number}/labels", {"labels": [LABEL]})


def warned(gh: GitHub, number: int) -> bool:
    for page in range(1, 50):
        items = gh.call("GET", f"issues/{number}/comments?per_page=100&page={page}") or []
        if any(MARKER in (c.get("body") or "") and c["user"]["type"] == "Bot" and
               "please review" in (c.get("body") or "") for c in items):
            return True
        if len(items) < 100:
            return False
    return False


def handle(gh: GitHub, event: dict) -> int:
    owner = gh.repo.split("/")[0]
    comment, issue = event.get("comment"), event.get("issue")
    number = (issue or event.get("pull_request") or {}).get("number")
    subject = comment or issue
    if not subject or not number:
        return 0
    if subject.get("author_association") in MAINTAINERS:
        return 0
    body = subject.get("body") or ""
    if MARKER in body and (subject.get("user") or {}).get("type") == "Bot":
        return 0  # this script's own notice or warning
    why = reasons(body)
    if not why:
        print(f"#{number}: nothing suspicious")
        return 0
    login = (subject.get("user") or {}).get("login", "?")
    print(f"#{number}: {'comment' if comment else 'issue'} by {login} flagged: {'; '.join(why)}")
    if comment:
        if not gh.hide(comment["node_id"]):
            # Review comments on a pull request's code live under pulls/, the rest under issues/.
            kind = "pulls" if "pull_request_review_id" in comment else "issues"
            gh.call("PATCH", f"{kind}/comments/{comment['id']}", {"body": notice(why)})
            print("replaced the comment's text with a notice (the original is in its edit history)")
        what = f"A comment by @{login}"
    else:
        what = "This issue's text"
    label(gh, number)
    if not warned(gh, number):
        gh.call("POST", f"issues/{number}/comments", {"body": warning(owner, what, why)})
    return 0


def main(argv: list[str]) -> int:
    command = argv[1] if len(argv) > 1 else ""
    if command == "scan" and len(argv) == 3:
        why = reasons(open(argv[2], encoding="utf-8").read())
        print("\n".join(why) if why else "nothing suspicious")
        return 0
    if command == "event":
        gh = GitHub(os.environ.get("GITHUB_REPOSITORY", "DeliciousMeatPop/Unknown-Sources"),
                    os.environ.get("GITHUB_TOKEN"))
        return handle(gh, json.load(open(os.environ["GITHUB_EVENT_PATH"], encoding="utf-8")))
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv))
