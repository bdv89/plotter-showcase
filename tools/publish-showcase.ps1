# publish-showcase.ps1 — Publie une version taguee sur la vitrine publique (github.com/bdv89/plotter-showcase).
#
#   .\tools\publish-showcase.ps1 -Tag v0.3.0            # controle anti-fuite puis publication
#   .\tools\publish-showcase.ps1 -Tag v0.3.0 -DryRun    # controle seulement
#
# La vitrine recoit UN commit par version : le contenu exact du tag, pose sur son main actuel, avec
# pour message la section du CHANGELOG. Les commits intermediaires du depot prive ne sont pas publies
# (une information interne ecrite puis corrigee entre deux versions resterait sinon lisible dans
# l'historique public). Le script refuse de publier si l'ajout contient une information interne :
#   - chaines : email professionnel, chemins internes, IP du LAN et Tailscale, nom du proxy interne
#     (en majuscules ; "Materia Nova" en casse normale est autorise), nom de CETTE machine et de
#     l'utilisateur courant (lus a l'execution : les ecrire ici les rendrait publics) ;
#   - fichiers : instructions d'assistants IA (CLAUDE*.md, AGENTS.md, .claude/), pools et
#     donnees (*.db, *.dpool, *.xls*, *.csv hors examples/demo-data), fichiers _tmp_*.
# En cas d'alerte : corriger, puis publier une nouvelle version.

param(
    [Parameter(Mandatory = $true)][string]$Tag,
    [switch]$DryRun
)

$ErrorActionPreference = 'Stop'
$repo = (Resolve-Path (Join-Path $PSScriptRoot '..')).Path
$showcaseUrl = 'https://github.com/bdv89/plotter-showcase.git'

& git -C $repo rev-parse --verify --quiet "refs/tags/$Tag" | Out-Null
if ($LASTEXITCODE -ne 0) { Write-Host "Tag $Tag introuvable." -ForegroundColor Red; exit 1 }

$contentPatterns = @(
    '(?i)@materianova\.be',
    '(?i)\b[a-z]:[\\/]+restart[\\/]',
    '\b10\.108\.\d+\.\d+',
    '\bMATERIA\b',
    '\b100\.(6[4-9]|[7-9]\d|1[01]\d|12[0-7])\.\d+\.\d+',
    "(?i)\b$([regex]::Escape($env:COMPUTERNAME))\b",
    "(?i)\b$([regex]::Escape($env:USERNAME))\b"
)
$filePatterns = @(
    '(^|/)CLAUDE[^/]*\.md$', '(^|/)AGENTS\.md$', '(^|/)\.claude/',
    '\.(db|dpool|sqlite|xlsx?)$', '(^|/)_tmp_'
)
$allowedCsv = '^(examples/demo-data/[^/]+|test_denoising)\.csv$|^examples/(demo-data|peo-agent-demo/data)/'

if (-not (& git -C $repo remote | Select-String -SimpleMatch -Pattern 'showcase')) {
    & git -C $repo remote add showcase $showcaseUrl
}
& git -C $repo fetch --quiet --no-tags showcase main
if ($LASTEXITCODE -ne 0) { Write-Host "git fetch de la vitrine a echoue." -ForegroundColor Red; exit 1 }
$base = & git -C $repo rev-parse FETCH_HEAD

# Message = section de la version dans le CHANGELOG du tag.
# Passage par des fichiers : PowerShell 5 recode les pipes, et les accents seraient perdus.
$version = $Tag.TrimStart('v')
$utf8 = New-Object System.Text.UTF8Encoding($false)
[Console]::OutputEncoding = $utf8
$changelog = (& git -C $repo show "${Tag}:CHANGELOG.md") -join "`n"
$section = [regex]::Match($changelog, "(?ms)^## \[$([regex]::Escape($version))\][^\n]*\n(.*?)(?=^## \[|\z)").Groups[1].Value.Trim()
if (-not $section) { Write-Host "Pas de section [$version] dans CHANGELOG.md." -ForegroundColor Red; exit 1 }
$trailers = (& git -C $repo log -1 --format='%(trailers)' $Tag) -join "`n"   # Co-Authored-By...
$message = "Release $Tag`n`n$section`n`n$($trailers.Trim())`n"

Write-Host "Controle anti-fuite de ce que $Tag ajoute a la vitrine..." -ForegroundColor Cyan
$problems = @()

# Lignes ajoutees depuis la derniere publication, et message.
$added = @(& git -C $repo diff --no-color $base $Tag | Where-Object { $_ -match '^\+' -and $_ -notmatch '^\+\+\+ ' })
$added += $message -split "`n"
foreach ($p in $contentPatterns) {
    $hits = $added | Select-String -CaseSensitive -Pattern $p | Select-Object -First 3
    foreach ($h in $hits) { $problems += "contenu [$p] : $($h.Line.Trim())" }
}

# Noms de fichiers du tag.
$names = & git -C $repo -c core.quotepath=off ls-tree -r --name-only $Tag
foreach ($n in $names) {
    foreach ($p in $filePatterns) { if ($n -match $p) { $problems += "fichier : $n" } }
    if ($n -match '\.csv$' -and $n -notmatch $allowedCsv) { $problems += "fichier de donnees : $n" }
}

if ($problems) {
    Write-Host "PUBLICATION REFUSEE : $($problems.Count) alerte(s)" -ForegroundColor Red
    $problems | Select-Object -Unique | ForEach-Object { Write-Host "  - $_" }
    exit 1
}
Write-Host "Aucune information interne detectee." -ForegroundColor Green

$msgFile = New-TemporaryFile
try {
    [IO.File]::WriteAllText($msgFile.FullName, $message, $utf8)
    $commit = & git -C $repo commit-tree "$Tag^{tree}" -p $base -F $msgFile.FullName
} finally { Remove-Item $msgFile.FullName }
if (-not $commit) { Write-Host "Creation du commit impossible." -ForegroundColor Red; exit 1 }
Write-Host "Commit prepare : $commit (sur $base)"
& git -C $repo show --stat --format='%an <%ae>%n%s' $commit
if ($DryRun) { exit 0 }

# Le tag public pointe sur le commit public, jamais sur celui du depot prive (il en publierait l'historique).
& git -C $repo push --atomic showcase "${commit}:refs/heads/main" "${commit}:refs/tags/$Tag"
if ($LASTEXITCODE -ne 0) { Write-Host "Push vers la vitrine refuse." -ForegroundColor Red; exit 1 }
Write-Host "Vitrine publiee : $Tag -> $showcaseUrl" -ForegroundColor Green
