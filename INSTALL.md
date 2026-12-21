# One-line installation

Put `Elysium-Linux-Windows-public-source.zip` in Downloads without extracting
it. These commands install to a fresh `Elysium-TV` folder under your home
directory and open Elysium in your default browser. For best compatibility
with the optional extension, use Brave or Chrome.

**Linux** (requires `unzip`; desktop opening uses `xdg-open`):

```bash
bash -c 'set -e; z="$HOME/Downloads/$1.zip"; d="$HOME/$2"; [ ! -e "$d" ] && [ ! -L "$d" ] || { echo "Already exists: $d"; exit 1; }; t=$(mktemp -d "$HOME/.elysium-XXXXXX"); trap "rm -rf -- \"$t\"" EXIT; unzip -tq "$z"; unzip -q "$z" -d "$t"; test -f "$t/Elysium/Elysium.html"; mv -nT -- "$t" "$d"; test ! -d "$t"; xdg-open "$d/Elysium/Elysium.html" || echo "Open $d/Elysium/Elysium.html"' _ Elysium-Linux-Windows-public-source Elysium-TV
```

**Windows** (paste into PowerShell, not Command Prompt):

```powershell
$ErrorActionPreference='Stop'; $name='Elysium-Linux-Windows-public-source'; $folder='Elysium-TV'; $z=Join-Path $HOME "Downloads/$name.zip"; $d=Join-Path $HOME $folder; if(Test-Path -LiteralPath $d){throw "Already exists: $d"}; $t=Join-Path $HOME ('.elysium-'+[guid]::NewGuid()); try { Expand-Archive -LiteralPath $z -DestinationPath $t; if(!(Test-Path -LiteralPath "$t/Elysium/Elysium.html" -PathType Leaf)){throw 'Invalid Elysium ZIP'}; [IO.Directory]::Move($t,$d); Start-Process -FilePath "$d/Elysium/Elysium.html" } finally { if(Test-Path -LiteralPath $t){Remove-Item -LiteralPath $t -Recurse -Force} }
```

Neither command overwrites an existing install. Change the destination name
if necessary. The launcher opens immediately; third-party account logins,
native game clients, and the optional Elysium Helper browser extension need
their own one-time setup. See WINDOWS.md and README.md.

For the private combined ZIP, substitute `Elysium-Private-TV` for the ZIP
basename and `Elysium-TV-Private` for the destination folder. Never share
the private ZIP or upload it to a public repository.
