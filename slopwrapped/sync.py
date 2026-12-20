"""Share exports between one person's computers through a private repo in their own GitHub account. Opt-in only."""
import base64
import json
import os
import subprocess

REPO = "slop-wrapped-sync"
SETTINGS = "settings.json"


def _gh(args, data=None):
    r = subprocess.run(["gh"] + args, input=data, capture_output=True)
    if r.returncode:
        raise RuntimeError(r.stderr.decode("utf-8", "ignore").strip()[:200] or "gh failed")
    return r.stdout


class Sync:
    def __init__(self, gh=_gh):
        self.gh = gh
        self.repo = gh(["api", "user", "--jq", ".login"]).decode().strip() + "/" + REPO
        self.files = {}

    def exists(self):
        try:
            info = json.loads(self.gh(["api", f"repos/{self.repo}"]))
        except RuntimeError as e:
            if "404" in str(e) or "Not Found" in str(e):
                return False
            raise
        if not info.get("private"):
            raise RuntimeError(f"{self.repo} is public. Make it private first: exports must not be public")
        return True

    def open(self):
        if not self.exists():
            self.gh(["repo", "create", self.repo, "--private", "--add-readme",
                     "--description", "My Slop Wrapped exports. Keep this private."])
            if not self.exists():
                raise RuntimeError("could not create the private sync repo")
        self.files = {f["name"]: f["sha"] for f in json.loads(self.gh(["api", f"repos/{self.repo}/contents"]))}

    def read(self, name):
        return self.gh(["api", f"repos/{self.repo}/contents/{name}", "-H", "Accept: application/vnd.github.raw"])

    def write(self, name, data):
        body = {"message": f"Update {name}", "content": base64.b64encode(data).decode()}
        if name in self.files:
            body["sha"] = self.files[name]
        self.gh(["api", "-X", "PUT", f"repos/{self.repo}/contents/{name}", "--input", "-"], json.dumps(body).encode())

    def excludes(self, mine):
        """What to leave out is shared too, so a new computer never exports a name excluded on another one."""
        old = json.loads(self.read(SETTINGS)).get("exclude", []) if SETTINGS in self.files else []
        both = sorted({x.lower() for x in list(mine) + old if x})
        if both != sorted(old):
            self.write(SETTINGS, json.dumps({"exclude": both}, indent=1).encode())
        return both

    def pull(self, out, year, own):
        """Download the other computers' exports. Returns their paths."""
        got = []
        for name in self.files:
            if name.startswith("export-") and name.endswith(f"-{year}.json") and name != own and "/" not in name and "\\" not in name:
                os.makedirs(out, exist_ok=True)
                path = os.path.join(out, name)
                with open(path, "wb") as f:
                    f.write(self.read(name))
                got.append(path)
        return got
