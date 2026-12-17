"""Build the plugin zips you upload to your Claude account (for Claude chat and every Claude Code session),
straight from each pack's latest GitHub version. Re-run any time to get updates, then re-upload.
Usage: python3 tools/build_account_zips.py OUT_DIR
Each zip holds what Claude loads (plugin manifest, skills, commands, agents, hooks, scripts, license),
not the repo's docs, tests or demo media. Every packed file is checked byte-for-byte against GitHub."""
import hashlib, json, os, re, shutil, subprocess, sys, tempfile

# (zip name, GitHub repo, plugin name in its marketplace)
PACKS = [
    ("marketing-skills", "coreyhaines31/marketingskills", "marketing-skills"),
    ("linkedin-agent", "Jakeschincariol/linkedin-agent-skill", "linkedin-agent"),
    ("founder-skill", "Jakeschincariol/founder-skill", "founder-skill"),
    ("whale-skill", "Jakeschincariol/whale-skill", "whale-skill"),
    ("replica-skill", "Jakeschincariol/replica-skill", "replica-skill"),
    ("product-skills", "alirezarezvani/claude-skills", "product-skills"),
    ("business-growth-skills", "alirezarezvani/claude-skills", "business-growth-skills"),
    ("finance-skills", "alirezarezvani/claude-skills", "finance-skills"),
    ("ui-ux-pro-max", "nextlevelbuilder/ui-ux-pro-max-skill", "ui-ux-pro-max"),
    ("humanizer", "blader/humanizer", "humanizer"),
    ("i-have-adhd", "ayghri/i-have-adhd", "i-have-adhd"),
    ("last30days", "mvanhorn/last30days-skill", "last30days"),
]
# Packs assembled from alirezarezvani plugins: (zip name, plugins to merge, skill names to leave out, description)
CLASH = set("ad-creative churn-prevention cold-email content-strategy copy-editing copywriting marketing-ideas "
            "marketing-psychology programmatic-seo seo-audit site-architecture".split())  # Corey Haines's pack has these names
EXTRAS_REPO = "alirezarezvani/claude-skills"
EXTRAS = [("marketing-extras", ["marketing-skills"], CLASH, "marketing skills that don't clash with coreyhaines31/marketingskills"),
          ("product-finance-extras", ["agile-product-owner", "apple-hig-expert", "code-to-prd", "research-summarizer",
                                      "business-investment-advisor"], set(), "single-skill product and finance plugins in one pack")]
RUNTIME = {".claude-plugin", "skills", "commands", "agents", "hooks", "scripts", "bin", ".mcp.json"}
NOT_RUNTIME = {".git", ".github", "tests", "test", "docs", "evals", "fixtures", "media", "screenshots", "gallery",
               "preview", "node_modules", "changelog.d", "assets"}


def clone(repo, cache):
    if repo not in cache:
        d = tempfile.mkdtemp()
        subprocess.run(["git", "clone", "-q", "--depth", "1", f"https://github.com/{repo}", d], check=True)
        cache[repo] = d
    return cache[repo]


def plugin_root(repo_dir, name):
    m = json.load(open(os.path.join(repo_dir, ".claude-plugin", "marketplace.json")))
    p = next(p for p in m["plugins"] if p["name"] == name)
    src = p.get("source", "./")
    return os.path.normpath(os.path.join(repo_dir, src if isinstance(src, str) else src.get("path", "./")))


def runtime_paths(root):
    """Top-level entries of a plugin that Claude loads."""
    pj = json.load(open(os.path.join(root, ".claude-plugin", "plugin.json")))
    keep = {e for e in os.listdir(root) if e in RUNTIME or e.upper().startswith("LICENSE")}
    skills = pj.get("skills")
    for s in ([skills] if isinstance(skills, str) else skills or []):
        top = os.path.normpath(s).split(os.sep)[0]
        if top == ".":  # the plugin root is itself a skill: keep everything that isn't docs, tests or media
            keep |= {e for e in os.listdir(root) if e not in NOT_RUNTIME and not re.match(r"README\.\w", e)}
        else:
            keep.add(top)
    return sorted(keep)


def copy_checked(src, dst):
    """Copy a file or tree; return [(dst file, sha256 of the source)] for the byte-for-byte check."""
    out = []
    if os.path.isfile(src):
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        shutil.copy2(src, dst)
        return [(dst, hashlib.sha256(open(src, "rb").read()).hexdigest())]
    for d, ds, fs in os.walk(src):
        ds[:] = [x for x in ds if x not in (".git", "node_modules", "__pycache__")]
        for f in fs:
            s = os.path.join(d, f)
            if os.path.islink(s):
                continue
            out += copy_checked(s, os.path.join(dst, os.path.relpath(s, src)))
    return out


def missing_refs(stage):
    """Files a skill or hook names by a relative path that are not in the zip (they would be broken)."""
    bad = []
    for d, _, fs in os.walk(stage):
        for f in fs:
            if f not in ("SKILL.md", "hooks.json"):
                continue
            text = open(os.path.join(d, f), errors="ignore").read()
            for ref in set(re.findall(r"\$\{CLAUDE_PLUGIN_ROOT\}/([\w./-]+\.\w+)", text)):
                if not os.path.exists(os.path.join(stage, ref)):
                    bad.append(f"{os.path.relpath(d, stage)}/{f} -> {ref}")
            for ref in set(re.findall(r"(?<![\w/.$-])((?:scripts|references|data|templates)/[\w./-]+\.\w+)", text)):
                if not os.path.exists(os.path.join(d, ref)):
                    bad.append(f"{os.path.relpath(d, stage)}/{f} -> {ref}")
    return bad


def main(out):
    out = os.path.abspath(out)
    shutil.rmtree(out, ignore_errors=True)
    os.makedirs(out)
    cache, report = {}, []
    jobs = [(z, r, p, None) for z, r, p in PACKS] + [(z, EXTRAS_REPO, None, x) for x in EXTRAS for z in [x[0]]]
    for zname, repo, pname, extra in jobs:
        repo_dir = clone(repo, cache)
        stage = os.path.join(out, zname)
        checks = []
        if pname:
            root = plugin_root(repo_dir, pname)
            for e in runtime_paths(root):
                checks += copy_checked(os.path.join(root, e), os.path.join(stage, e))
        else:  # assembled pack: the skills of several plugins, minus names another pack already has
            _, plugin_names, leave_out, about = extra
            names = []
            for pn in plugin_names:
                root = plugin_root(repo_dir, pn)
                skill_dir = os.path.join(root, "skills")
                for n in sorted(os.listdir(skill_dir)):
                    if os.path.exists(os.path.join(skill_dir, n, "SKILL.md")) and n not in leave_out and n != pn:
                        checks += copy_checked(os.path.join(skill_dir, n), os.path.join(stage, "skills", n))
                        names.append(n)
                    elif n == pn and len(plugin_names) > 1:  # a one-skill plugin: its skill shares the plugin's name
                        checks += copy_checked(os.path.join(skill_dir, n), os.path.join(stage, "skills", n))
                        names.append(n)
            checks += copy_checked(os.path.join(repo_dir, "LICENSE"), os.path.join(stage, "LICENSE"))
            ver = json.load(open(os.path.join(plugin_root(repo_dir, plugin_names[0]), ".claude-plugin", "plugin.json"))).get("version", "1.0.0")
            os.makedirs(os.path.join(stage, ".claude-plugin"))
            json.dump({"name": zname, "version": ver, "author": {"name": "Alireza Rezvani"}, "repository": f"https://github.com/{repo}",
                       "description": f"{len(names)} {about}, from {repo}."},
                      open(os.path.join(stage, ".claude-plugin", "plugin.json"), "w"), indent=2)
        changed = [d for d, h in checks if hashlib.sha256(open(d, "rb").read()).hexdigest() != h]
        assert not changed, f"{zname}: copy differs from GitHub: {changed[:3]}"
        skills = sum(1 for d, _, fs in os.walk(stage) if "SKILL.md" in fs)
        refs = missing_refs(stage)
        shutil.make_archive(stage, "zip", stage)
        valid = subprocess.run(["claude", "plugin", "validate", stage], capture_output=True, text=True).stdout
        ok = "Validation passed" in valid
        report.append((zname, repo, skills, os.path.getsize(stage + ".zip") // 1024, ok, refs))
        shutil.rmtree(stage)
    for z, r, n, kb, ok, refs in report:
        print(f"{z + '.zip':28} {n:3} skills {kb:6} KB  {'valid' if ok else 'INVALID'}  {r}" + (f"  missing refs: {refs[:3]}" if refs else ""))
    for d in cache.values():
        shutil.rmtree(d, ignore_errors=True)
    assert all(ok for *_, ok, _ in report), "a zip failed plugin validation"


if __name__ == "__main__":
    main(sys.argv[1])
