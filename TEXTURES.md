# Textures and surface styles

Open **Theme → Texture** or **Settings → Texture**. On the private launcher,
use **Settings → Appearance → Texture**. Choose a finish independently of your
color palette or wallpaper. **Dark Aero** is the unchanged default and reset
option. The setting stays in your current browser profile.

| Finish | What changes |
|---|---|
| Dark Aero | Original clear glass and high-contrast reflections |
| Minimal Matte | Flat surfaces with fine edges |
| Industrial | Fine steel ribs and inset frames |
| Classic Deck | Square black bezels and phosphor-green edges, inspired by Winamp Classic |
| Silverline | Brushed alloy and convex highlights, inspired by Winamp Modern |
| Carbon Bento | Layered graphite panels, inspired by Winamp Bento |
| Aqua Capsules | Rounded, translucent highlights inspired by Mac OS X Aqua |
| Blue Luna | Early Windows-style blue beveled chrome |
| Oxygen Graphite | Soft graphite contours with a fine keyline |
| Amber Ambiance | Warm charcoal with a restrained copper trim |

There are six independent collections, with **82 total surfaces**:

- **Core (10):** the original finishes above.
- **Handheld (20):** pixel dialogue frames inspired by classic handheld menu choices, including multicolor circuitry, chrome, mosaic, frost, jewels, lace, and ribbon borders.
- **Player (12):** Winamp-era inspired phosphor, brushed alloy, orange anodized, biomechanical copper, acid green, violet, compact rack and LCD finishes.
- **Desktop heritage (18):** original adaptations of Enlightenment DR16/DR17, Moksha, Window Maker, AfterStep, FVWM, Fluxbox, CDE, ROX, Trinity, Clearlooks, IceWM, BeOS, IRIX, Amiga Workbench and OS/2.
- **Console heritage (10):** inspired by GameCube, Dreamcast, PS2, PSP/PS3 XMB, Xbox and Xbox 360, Saturn, Wii, Vita and Switch.
- **Game interfaces (12):** Emerald, Diamond, Pearl and Platinum-inspired menus; Watch Dogs ctOS, DedSec and Legion; Cyberpunk Night City, Netrunner, Militech and amber HUD variants.

These are original, lightweight CSS surfaces and small generated vector borders, not imported skins. Spacing,
controller navigation, wallpaper, animations and shortcuts are unchanged.
The preview grid is created only when opened, one collection at a time. Pixel frame vectors are generated only on demand and cached locally. No downloaded images, fonts,
background animation, continuous blur, or network requests are involved.

Design references: [Winamp’s built-in Classic, Modern and Bento skins](https://support.winamp.com/winamp-desktop-player-for-windows),
[Apple’s Aqua introduction](https://www.apple.com/newsroom/2000/01/05Apple-Unveils-Mac-OS-X/),
[Window Maker’s dock and screenshots](https://www.windowmaker.org/screenshots/), [Enlightenment](https://www.enlightenment.org/about-enlightenment), [Bodhi Moksha](https://www.bodhilinux.com/moksha-desktop/), [FVWM’s decorations](https://www.fvwm.org/Wiki/Decor/), [ROX Desktop](https://rox.sourceforge.net/desktop/screenshots.html), [Trinity](https://www.trinitydesktop.org/about.php), [Fluxbox](https://fluxbox.org/features/), [CDE](https://sourceforge.net/p/cdesktopenv/wiki/Home/), [Nintendo’s Diamond/Pearl menu manual](https://csassets.nintendo.com/noaext/image/private/t_KA_PDF/DS_Pokemon_Diamond), [Watch Dogs 2 UI team lead portfolio](https://www.alexricher.com/games/watch-dogs-2/), [CD Projekt RED press center](https://press.cdprojektred.com/en/238/604), and [Kodi’s separate TV skin settings](https://kodi.wiki/view/Settings/Interface/Skin).

## Wallpaper sources

Wallpaper and texture are independent. **Choose local image** imports a
JPG, PNG, or WebP on either OS and saves a bounded still up to 4K in the
current browser profile. **Use theme wallpaper** restores the theme's
original art. Total Blackout stays black.

On Windows, optional **Wallpaper Engine setup** invokes the installed Steam
app's documented [getWallpaper command](https://help.wallpaperengine.io/en/functionality/cli.html#get-current-wallpaper)
only when you request an import. Run Wallpaper Engine first. Elysium copies a
static image or the current project's still preview, not its scene, video,
web code, or executable. It isn't synchronized continuously; use the same
Settings action to refresh. Public first-run setup can opt in before first
launch. The native integration needs the v35-or-newer launcher updating
to v37, while v34 can still use local image import and textures through
its browser-only update.

Wallpaper Engine does not provide an official [Linux desktop client](https://help.wallpaperengine.io/en/functionality/linuxmacos.html).
Use a local image on Linux or from any provider you already maintain.
Wallpaper Engine handles wallpaper authoring and playback; Elysium's
surface textures still control the launcher interface.

For a custom wallpaper or imported still, **Adapt colors to wallpaper** is
optional and off by default. Elysium samples a tiny thumbnail once on
selection, derives restrained dark surfaces and a bright contrast accent,
and applies those colors to the favicon and theme-reactive elements. There
is no frame sampling or wallpaper polling. Turning it off restores the
selected preset immediately; it does not change the texture.
