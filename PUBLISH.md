# Publish the clean Elysium source

Use this clean source tree only, not a folder copied from an installed
launcher. It intentionally omits private hostnames, profiles, wallpapers,
monitoring scripts and browser data.

Create a new empty public GitHub repository called `elysium-launcher`, or
use the GitHub CLI on a signed-in computer:

```sh
git init -b main
git add .
git commit -m 'Initial Elysium launcher release'
gh repo create elysium-launcher --public --source=. --push
```

One source tree supports both platforms: Windows users start with
`Open-Elysium-Windows.cmd`; Linux users use `python3 install.py` or open the
local HTML. The same source ZIP can be shared with both.

The public repository is the only update feed. Keep the baseline source ZIP
installable without network access; publish reviewed update assets for later
versions as documented in [UPDATE.md](UPDATE.md). Never upload the separate
private bootstrap or a private install tree to a public release.
