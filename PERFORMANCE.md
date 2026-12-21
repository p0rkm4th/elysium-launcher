# Launcher performance

The v35 update keeps the established layout and transparent-glass styling.
The theme icon redraws only when the theme changes. Desktop launcher and
Play settings use the same loopback helper, not separate processes.

Measured in headless Chromium at 3840×2160, alternating three v34 and three
v35 runs, no gamepad or streaming tab. The adaptive Underworld scene kept
28 frames per 4.6-second window in both builds. It painted 3.97M canvas
pixels versus 4.91M before (19.2% fewer). A burst of 250 synthetic pointer
events reset 250 timers on v34 and zero extra timers on v35. No canvas frames
were painted in either build at rest or during the simulated hidden interval.
The measured motion renderer task times overlapped (v34: 19.5–34.7 ms;
v35: 28–36.6 ms), so this does not establish a CPU, battery, or GPU-memory
saving. JS heap snapshots are not total browser memory or fan measurements.

The default is adaptive (576 px canvas width); full-motion retains the previous
640 px ceiling. Hidden tabs pause motion and the clock. This follows
[Chrome's guidance on background work](https://developer.chrome.com/blog/background_tabs).
No continuous blur, CSS animation, or new network requests were added for the app icon.

To rerun with Playwright and a local Chromium:
```sh
ELYSIUM_TEST_BROWSER=/path/to/chromium node tests/resource.cjs /path/to/v34 /path/to/candidate
```

The v37 texture and wallpaper controls are opt-in. The untouched Dark Aero
home was pixel-identical to v36 at 1280×720 in the browser fixture (clock masked).
The Classic Deck test showed zero live CSS animations. Texture previews are
built once, only when expanded. Wallpaper Engine import is on demand and
copies one static snapshot; it does not poll, start a second renderer, or
add a video decode loop.

v37 adds no idle or hidden canvas frames: in three alternating 4K trials,
both v36 and v37 drew zero idle/hidden frames and the same 28 motion frames
and 3,967,488 canvas pixels per motion window. Median renderer task time over
that 4.6-second window was 36.6 ms on v36 and 44.3 ms on the v37 texture build.
These brief software-rendered trials do not show a CPU reduction and aren't a
hardware power measurement. The optional palette samples one 24×16 thumbnail
per changed image; selecting or leaving off the feature adds no frame loop.
