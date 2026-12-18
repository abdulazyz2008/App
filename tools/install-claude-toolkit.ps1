# Installs your Claude Code coding tools for every repo (user level), straight from GitHub. Windows version.
# Run once: powershell -ExecutionPolicy Bypass -File tools\install-claude-toolkit.ps1   Re-run any time to update.
# Needs claude, git and python; graphify also needs uv or pipx. Content packs live on your Claude account instead.
$ErrorActionPreference = "Continue"
$fails = 0
function Run([string[]]$cmd) {
  & $cmd[0] $cmd[1..($cmd.Length - 1)] *> $null
  if ($LASTEXITCODE -ne 0) { Write-Host "FAILED: $($cmd -join ' ')"; $script:fails++ }
}

# 1. Whole plugins from their GitHub marketplaces: owner/repo, marketplace name, plugins
$plugins = @(
  @("alirezarezvani/claude-skills", "claude-code-skills", @("pw", "self-improving-agent", "karpathy-coder", "i18n-localization")),
  @("DietrichGebert/ponytail", "ponytail", @("ponytail")),
  @("open-gsd/gsd-core", "gsd-core", @("gsd-core")),
  @("vercel-labs/agent-browser", "agent-browser", @("agent-browser"))
)
foreach ($p in $plugins) {
  claude plugin marketplace add $p[0] *> $null
  claude plugin marketplace update $p[1] *> $null
  foreach ($name in $p[2]) {
    Run @("claude", "plugin", "install", "$name@$($p[1])", "--scope", "user")
    claude plugin update "$name@$($p[1])" --scope user *> $null
  }
}

# 2. Single skills, commands and agents copied from GitHub into ~/.claude (only the folders listed are downloaded)
$claude = Join-Path $HOME ".claude"
function Copy-From([string]$repo, [string[]]$paths) {
  $tmp = Join-Path ([IO.Path]::GetTempPath()) ([guid]::NewGuid())
  git clone -q --depth 1 --filter=blob:none --sparse "https://github.com/$repo" $tmp *> $null
  if ($LASTEXITCODE -eq 0) { git -C $tmp sparse-checkout set --no-cone @paths *> $null }
  if ($LASTEXITCODE -ne 0) { Write-Host "FAILED: download from $repo"; $script:fails++; return }
  foreach ($p in $paths) {
    $kind = if ($p -match "(^|/)commands/") { "commands" } elseif ($p -match "(^|/)agents/") { "agents" } else { "skills" }
    $dest = Join-Path (Join-Path $claude $kind) (Split-Path $p -Leaf)
    New-Item -ItemType Directory -Force (Split-Path $dest) | Out-Null
    $src = Join-Path $tmp $p
    if (Test-Path $src) { Remove-Item -Recurse -Force $dest -ErrorAction SilentlyContinue; Copy-Item -Recurse $src $dest }
    else { Write-Host "FAILED: $repo has no $p"; $script:fails++ }
  }
  Remove-Item -Recurse -Force $tmp -ErrorAction SilentlyContinue
}
$E = "engineering-team/skills"; $A = "engineering/skills"
Copy-From "alirezarezvani/claude-skills" @("$E/code-reviewer", "$E/email-template-builder", "$E/epic-design", "$E/senior-backend",
  "$E/senior-frontend", "$E/senior-fullstack", "$E/senior-prompt-engineer", "$E/stripe-integration-expert", "$A/agent-designer",
  "$A/agent-workflow-designer", "$A/browser-automation", "$A/database-designer", "$A/full-page-screenshot", "$A/mcp-server-builder", "$A/rag-architect")
Copy-From "affaan-m/ECC" @("skills/api-design", "skills/fastapi-patterns", "skills/python-patterns", "skills/python-testing",
  "skills/verification-loop", "commands/python-review.md", "commands/fastapi-review.md", "commands/test-coverage.md",
  "agents/planner.md", "agents/python-reviewer.md", "agents/fastapi-reviewer.md")
Copy-From "vercel-labs/skills" @("skills/find-skills")

# 3. graphify: a command-line tool plus its skill
if (Get-Command uv -ErrorAction SilentlyContinue) { Run @("uv", "tool", "install", "--upgrade", "graphifyy") }
elseif (Get-Command pipx -ErrorAction SilentlyContinue) { pipx install graphifyy *> $null; if ($LASTEXITCODE -ne 0) { pipx upgrade graphifyy *> $null } }
else { Write-Host "SKIPPED: graphify (install uv or pipx first)" }
if (Get-Command graphify -ErrorAction SilentlyContinue) { Run @("graphify", "install", "--platform", "claude") }

# 4. agent-browser needs its command-line tool and a browser
if (Get-Command npm -ErrorAction SilentlyContinue) {
  npm i -g agent-browser *> $null
  if ($LASTEXITCODE -eq 0) { Run @("agent-browser", "install") } else { Write-Host "FAILED: agent-browser"; $fails++ }
} else { Write-Host "FAILED: agent-browser (needs npm)"; $fails++ }

if ($fails -eq 0) { Write-Host "Claude toolkit installed. Start a new Claude Code session to load it." }
else { Write-Host "$fails step(s) failed, see above." }
