"""Pack the repo's .claude/skills into plugin zips to upload to a Claude account (Customize > Plugins > upload).
Packs follow SKILLS-CATALOG.md sections. Skips skills already on the account or shipped by the plugins the
cloud setup script installs at user scope. Usage: python3 tools/build_account_plugins.py OUT_DIR"""
import json, os, re, shutil, sys
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SKILLS = os.path.join(ROOT, '.claude', 'skills')
PACKS = {  # catalog section -> (plugin name, source repo)
    'Founder pack': ('founder', 'Jakeschincariol/founder-skill'),
    'Whale pack': ('whale', 'Jakeschincariol/whale-skill'),
    'Marketing (Corey Haines)': ('marketing-playbooks', 'coreyhaines31/marketingskills'),
    'Marketing (original pack)': ('marketing-content', 'alirezarezvani/claude-skills'),
    'UI/UX Pro Max (design)': ('uiux', 'nextlevelbuilder/ui-ux-pro-max-skill'),
    'Product': ('product', 'alirezarezvani/claude-skills'),
    'Business growth': ('growth', 'alirezarezvani/claude-skills'),
    'Finance': ('finance', 'alirezarezvani/claude-skills'),
    'Replica pack': ('replica', 'Jakeschincariol/replica-skill'),
    'Research': ('research', 'mvanhorn/last30days-skill'),
    'Writing & output style': ('writing', 'blader/humanizer, ayghri/i-have-adhd'),
    'Engineering': ('engineering', 'alirezarezvani/claude-skills'),
    'Advanced engineering': ('engineering', 'alirezarezvani/claude-skills'),
    'Browser & Python': ('browser-python', 'vercel-labs/agent-browser, affaan-m/ECC'),
}
# On the account already (superpowers plugin, uploaded replica-*) or shipped by pw/self-improving-agent/karpathy-coder/grill-me.
SKIP = set('''brainstorming diagnosing-superpowers dispatching-parallel-agents executing-plans finishing-a-development-branch
receiving-code-review requesting-code-review subagent-driven-development systematic-debugging test-driven-development
using-git-worktrees using-superpowers verification-before-completion writing-plans writing-skills
replica-diff replica-entrepreneur replica-recon browserstack coverage extract fix generate grill-me karpathy-coder
memory-review memory-status migrate promote pw-init pw-review pw remember report self-improving-agent testrail'''.split())

def main(out):
    cat = open(os.path.join(ROOT, 'SKILLS-CATALOG.md'), encoding='utf-8').read()
    packs = {}
    for sec in re.split(r'^## ', cat, flags=re.M)[2:]:
        title = re.sub(r'\s*\(\d+\)$', '', sec.split('\n')[0])
        if title not in PACKS: continue  # Superpowers, Playwright, Self-improving: fully covered elsewhere
        name, repo = PACKS[title]
        names = [n for n in re.findall(r'^\| `/([a-z0-9-]+)`', sec, re.M) if n not in SKIP]
        packs.setdefault(name, (repo, []))[1].extend(names)
    shutil.rmtree(out, ignore_errors=True)
    total = 0
    for name, (repo, names) in packs.items():
        root = os.path.join(out, name)
        for n in names:
            dst = os.path.join(root, 'skills', n)
            shutil.copytree(os.path.join(SKILLS, n), dst, ignore=shutil.ignore_patterns('__pycache__'))
            for dp, _, fs in os.walk(dst):  # skills that point at their repo location must point inside the plugin
                for f in fs:
                    if f.endswith('.md'):
                        p = os.path.join(dp, f); t = open(p, encoding='utf-8').read()
                        u = t.replace('${CLAUDE_PLUGIN_ROOT}/.claude/skills/', '${CLAUDE_PLUGIN_ROOT}/skills/') \
                             .replace('cp .claude/skills/', 'cp ${CLAUDE_PLUGIN_ROOT}/skills/')
                        if u != t: open(p, 'w', encoding='utf-8').write(u)
        os.makedirs(os.path.join(root, '.claude-plugin'))
        json.dump({'name': name, 'version': '1.0.0', 'author': {'name': 'abdulazyz2008'}, 'description': f'{len(names)} skills: {", ".join(names)}. Source: {repo}.'},
                  open(os.path.join(root, '.claude-plugin', 'plugin.json'), 'w'))
        for lic in os.listdir(SKILLS):  # keep the MIT notices with the copies
            if lic.endswith('LICENSE') and lic.split('-')[0].lower() in (name + repo).lower().replace('ui-ux', 'uiux'):
                shutil.copy(os.path.join(SKILLS, lic), root)
        shutil.make_archive(root, 'zip', root)
        shutil.rmtree(root)
        total += len(names)
        print(f'{name}.zip  {len(names)} skills  {os.path.getsize(root + ".zip") // 1024} KB')
    print('total', total)
    assert total == len(set(sum((v[1] for v in packs.values()), []))), 'a skill landed in two packs'

if __name__ == '__main__':
    main(os.path.abspath(sys.argv[1]))
