"""Yerel GitHub CLI'dan izlenen repoların kısa özetini alır; --publish ile toplayıcının ayar dizinine yazar.

Toplayıcının kendi jetonu yetmediğinde (başka hesabın özel reposu gibi) kullanılır. Giden yalnız zamanlar,
açık PR sayısı, kontrol sonucu, dil ve arşiv bilgisidir; kod, başlık ve kullanıcı adı aktarılmaz.

  python repo_sync.py --repolar repolar.json                      # ekrana basar
  python repo_sync.py --repolar repolar.json --publish monitor-host   # ssh → ayar/github-ozet.json
"""
import argparse
import json
import shutil
import subprocess
import sys
import time
from datetime import datetime, timezone

GH = shutil.which("gh") or "gh"
SSH = shutil.which("ssh") or "ssh"
SINIR = 20
# GitHub yanıtının hiçbir kısmı kabuk komutuna eklenmez. Sadece JSON, SSH stdin'de.
WRITE = """set -eu
cd "${KORDON_AYAR:-$HOME/kordon/ayar}"
umask 077
tmp=$(mktemp .github-ozet-XXXXXXXX)
trap 'rm -f -- "$tmp"' EXIT
cat > "$tmp"
python3 -c 'import sys,json; d=json.load(open(sys.argv[1])); assert 0<len(d["liste"])<=%d' "$tmp"
mv -f -- "$tmp" github-ozet.json
""" % SINIR


def load(path):
    with open(path, encoding="utf-8") as f:
        rows = json.load(f)
    repos = tuple(r["repo"] for r in rows if isinstance(r, dict) and isinstance(r.get("repo"), str)
                  and r["repo"].count("/") == 1)
    return repos[:SINIR]


def query(repos):
    rows = []
    for i, repo in enumerate(repos):
        owner, name = repo.split("/")
        rows.append('r%d:repository(owner:%s,name:%s) {' % (i, json.dumps(owner), json.dumps(name)) + """
          nameWithOwner pushedAt isArchived primaryLanguage { name }
          pullRequests(states:OPEN) { totalCount }
          defaultBranchRef { target { ... on Commit { committedDate statusCheckRollup { state } } } }
        }""")
    return "query { " + "\n".join(rows) + " }"


def timestamp(value):
    if value:
        return datetime.fromisoformat(value.replace("Z", "+00:00")).astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def summary(data, repos):
    result = {}
    for i, repo in enumerate(repos):
        row = data.get("r%d" % i)
        if not row or row.get("nameWithOwner", "").casefold() != repo.casefold():
            continue
        tip = (row.get("defaultBranchRef") or {}).get("target") or {}
        status = (tip.get("statusCheckRollup") or {}).get("state")
        result[repo] = {
            "push": timestamp(row.get("pushedAt")),
            "commit": timestamp(tip.get("committedDate")),
            "pr": (row.get("pullRequests") or {}).get("totalCount"),
            "kontrol": status if status in ("SUCCESS", "PENDING", "FAILURE", "ERROR", "EXPECTED") else None,
            "dil": (row.get("primaryLanguage") or {}).get("name"),
            "arsiv": row.get("isArchived") is True,
        }
    return {"ts": int(time.time()), "liste": result}


def sync(repos, host=None):
    p = subprocess.run([GH, "api", "graphql", "--hostname", "github.com", "-f", "query=" + query(repos)],
                       capture_output=True, timeout=45, stdin=subprocess.DEVNULL)
    out = summary(json.loads(p.stdout).get("data") or {}, repos)
    if not out["liste"]:
        raise ValueError("Özet yok")
    if host:
        subprocess.run([SSH, "-T", "-o", "BatchMode=yes", "-o", "StrictHostKeyChecking=yes",
                        "-o", "ConnectTimeout=8", "-o", "ForwardAgent=no", host, WRITE],
                       input=json.dumps(out).encode("ascii"), timeout=25, check=True, capture_output=True)
    return out


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--repolar", required=True, help="toplayıcının repolar.json dosyası")
    p.add_argument("--publish", metavar="SSH_HOST")
    args = p.parse_args()
    try:
        repos = load(args.repolar)
        out = sync(repos, args.publish)
        print("Güncellenen repo: %d/%d" % (len(out["liste"]), len(repos)))
        if not args.publish:
            print(json.dumps(out, ensure_ascii=True))
        sys.exit(0 if len(out["liste"]) == len(repos) else 2)
    except Exception as error:
        print("Özet alınamadı", type(error).__name__, file=sys.stderr)
        sys.exit(1)
