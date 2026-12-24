"""GitHub, through the `gh` command the person is already logged in to. Works across every computer they used."""
import json
import re
import subprocess
from datetime import datetime

from .model import parse_time
from .sync import REPO as SYNC_REPO

AI_TAG = re.compile(r"co-authored-by:.*(claude|codex|cursor|copilot|gemini|antigravity|grok)|generated with .*claude code", re.I)
MAX_PAGES = 20
REPOS = """query($c:String){viewer{login repositories(first:100,after:$c,ownerAffiliations:OWNER,isFork:false){
pageInfo{hasNextPage endCursor} nodes{name nameWithOwner isPrivate isEmpty createdAt pushedAt primaryLanguage{name}}}}}"""
HISTORY = """query($o:String!,$n:String!,$s:GitTimestamp!,$u:GitTimestamp!,$c:String){repository(owner:$o,name:$n){
defaultBranchRef{target{... on Commit{history(first:100,after:$c,since:$s,until:$u){pageInfo{hasNextPage endCursor}
nodes{committedDate additions deletions message parents{totalCount} author{user{login}}}}}}}}}"""


def _gql(query, **kw):
    cmd = ["gh", "api", "graphql", "-f", "query=" + query]
    for k, v in kw.items():
        if v is not None:
            cmd += ["-f", f"{k}={v}"]
    r = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8")
    if r.returncode:
        raise RuntimeError(r.stderr.strip()[:200] or "gh failed")
    return json.loads(r.stdout)["data"]


def own_commits(nodes, login):
    """The person's commits without merges, and with rebased copies of the same commit counted once."""
    out, seen = [], set()
    for c in nodes:
        who = ((c.get("author") or {}).get("user") or {}).get("login") or ""
        key = (c["message"], c["additions"], c["deletions"])
        if who.lower() != login.lower() or c["parents"]["totalCount"] > 1 or key in seen:
            continue
        seen.add(key)
        out.append([parse_time(c["committedDate"]).isoformat(timespec="seconds"), c["additions"], c["deletions"],
                    bool(AI_TAG.search(c["message"]))])
    return sorted(out)


def collect(ctx, gql=_gql):
    repos, notes, cursor, login = [], [], None, ""
    while True:
        v = gql(REPOS, c=cursor)["viewer"]
        login, page = v["login"], v["repositories"]
        repos += page["nodes"]
        if not page["pageInfo"]["hasNextPage"]:
            break
        cursor = page["pageInfo"]["endCursor"]
    out, dropped, empty, failed = [], 0, 0, 0
    start = datetime(ctx.year, 1, 1).astimezone().isoformat()
    end = datetime(ctx.year + 1, 1, 1).astimezone().isoformat()
    for r in repos:
        if r["name"] == SYNC_REPO:  # our own storage is not one of their projects
            continue
        if ctx.excluded(r["nameWithOwner"]):
            dropped += 1
            continue
        if r["isEmpty"]:
            empty += 1
            continue
        if int((r["pushedAt"] or "0")[:4]) < ctx.year:
            continue
        nodes, cursor, pages = [], None, 0
        owner, name = r["nameWithOwner"].split("/")
        try:
            while pages < MAX_PAGES:
                ref = gql(HISTORY, o=owner, n=name, s=start, u=end, c=cursor)["repository"]["defaultBranchRef"]
                if not ref:
                    break
                h = ref["target"]["history"]
                nodes, pages = nodes + h["nodes"], pages + 1
                if not h["pageInfo"]["hasNextPage"]:
                    break
                cursor = h["pageInfo"]["endCursor"]
            else:
                notes.append(f"{'a private repo' if r['isPrivate'] else name}: only the newest {MAX_PAGES * 100} commits were read")
        except RuntimeError:
            failed += 1
            continue
        out.append({"name": name, "private": r["isPrivate"], "created": parse_time(r["createdAt"]).isoformat(),
                    "pushed": parse_time(r["pushedAt"]).isoformat(), "language": (r["primaryLanguage"] or {}).get("name"),
                    "commits": own_commits(nodes, login)})
    if empty:
        notes.append(f"{empty} empty repos were left out")
    if failed:
        notes.append(f"{failed} repos could not be read from GitHub")
    return {"login": login, "repos": out}, notes
