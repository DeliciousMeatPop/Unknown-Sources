<div align="center">

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/media/unknown-sources.svg">
  <img src="docs/media/unknown-sources-dark.svg" width="160" alt="Unknown Sources logo">
</picture>

# Unknown Sources

**A fork of [Venture](https://github.com/Villagers654/Venture), the Meta Quest emulator for PC VR.**

Unknown Sources is Venture by [Villagers654](https://github.com/Villagers654) with one opt-in addition: a **dev identity** for
development builds and apps from outside the Meta store. Everything else, the emulator, the runtime, the renderer and the
launcher, is upstream Venture. See [What's different in this fork](#whats-different-in-this-fork).

[**Download**](https://github.com/DeliciousMeatPop/Unknown-Sources/releases/latest) · [Report an issue](https://github.com/DeliciousMeatPop/Unknown-Sources/issues) · [**Upstream Venture**](https://github.com/Villagers654/Venture)

<a href="https://ko-fi.com/Villagers654"><img src="https://ko-fi.com/img/githubbutton_sm.svg" alt="Support upstream Venture's author, Villagers654, on Ko-fi"></a><br>
<sub>This Ko-fi button supports Villagers654, the author of upstream Venture. It does not go to the maintainer of this fork.</sub>

<img src="docs/media/launcher.webp" width="760" alt="The launcher (upstream Venture's): game library, a download in progress and Batman: Arkham Shadow ready to play">

</div>

## This is a Venture fork

**Unknown Sources is not a separate emulator.** It is [Venture](https://github.com/Villagers654/Venture), forked, with one small
feature added on top. It follows upstream closely and pulls in Venture's releases as they come out.

- **Why the different name?** Venture's author asked that this fork not use the Venture name or logo, because dev identity
  relaxes the ownership checks Venture enforces, and Venture's name stands for enforcing them. This fork respects that.
  Unknown Sources is named after Android's "install from unknown sources" setting, which is what dev identity is for.
- **Want the original?** If you only play games you bought on the Meta store, use
  [upstream Venture](https://github.com/Villagers654/Venture). It is the real project and gets every fix first.
- **Where to report problems.** Anything that also happens in upstream Venture belongs
  [in Venture's issues](https://github.com/Villagers654/Venture/issues). Only problems with dev identity, or that happen in
  Unknown Sources and not in Venture, belong [here](https://github.com/DeliciousMeatPop/Unknown-Sources/issues).
- **Not endorsed by Venture.** Villagers654 and the Venture project do not maintain, support or endorse this fork.

## Credit where it's due

**Everything that matters here was built by [Villagers654](https://github.com/Villagers654).** Venture is his project: the ARM JIT integration, the Quest runtime and platform services, the OpenXR renderer, the launcher, the installer and packaging, the test suite, the compatibility work behind "25 games out of 25", and the countless hours of reverse-engineering and debugging that made running Quest games on PC feel easy. This fork adds one small opt-in feature on top of that foundation, and it would not exist without his work.

Thank you, Villagers654, for building something this ambitious, this fast and this well, and for releasing it as free and open source so that others can build on it. If Venture is useful to you, please support him directly: [star the upstream project](https://github.com/Villagers654/Venture) and use the Ko-fi button above.

## Why Venture (and so this fork)

These are upstream Venture's results. Unknown Sources runs the same emulator, so they apply here too.

- **Fast.** Venture had the highest average fps and 1% lows in all seven games we compared.
- **Compatible.** Over 100 Quest games are confirmed playable on PC.
- **Straight to your hardware.** Every game runs as an ordinary PC process that renders on your GPU and talks to your headset through OpenXR.
- **Simple.** Sign in with Meta, install, press Play. Your games can show up in your Steam library too.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/media/perf-dark.png">
  <source media="(prefers-color-scheme: light)" srcset="docs/media/perf-light.png">
  <img src="docs/media/perf-light.png" width="100%" alt="Average fps in seven games: Venture is faster in every one">
</picture>

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/media/lows-dark.png">
  <source media="(prefers-color-scheme: light)" srcset="docs/media/lows-light.png">
  <img src="docs/media/lows-light.png" width="100%" alt="1% low fps in seven games: Venture is faster in every one">
</picture>

## What's different in this fork

Unknown Sources tracks upstream Venture and adds one thing: a **dev identity** for apps that can't sign in through the Meta store, such as your own builds or games from other stores.

- **What it does.** An app with dev identity starts as a local "Developer" user: no Meta account is read or contacted, platform calls (user, leaderboards, achievements, in-app purchase reads) get local answers, and the ownership check is not performed.
- **Off by default, per app.** Nothing changes for any app you don't opt in. Store games keep Meta sign-in, ownership checks and purchases exactly as upstream.
- **Turn it on.** Press **Play** on a game whose package name has a `dev` segment (for example `com.dev.studio.game` or `dev.studio.game`) and the launcher asks once. For any other app, open the game's **more** menu and choose **Use dev identity**. From a terminal: `venture-cli play GAME --dev-identity` (saved), `--no-dev-identity` to turn it off.
- **Visible.** The game's page shows a **DEV IDENTITY** badge while it is on, and the logs say so.
- **Updates.** The launcher's update check follows Unknown Sources' [releases](https://github.com/DeliciousMeatPop/Unknown-Sources/releases), not upstream's.

Dev identity is for developers and for software that isn't sold through the Meta store. Read the [disclaimer](#dev-identity-disclaimer) before using it.

### Install and play

1. Download `Venture-windows64-setup.exe` (the file keeps upstream's name; it installs Unknown Sources) from [Releases](https://github.com/DeliciousMeatPop/Unknown-Sources/releases/latest) and run it.
   On Linux, install the package for your distribution (`.deb`, `.rpm`, AUR `venture-bin`, AppImage or Flatpak), or extract the `.tar.gz` anywhere.
2. Start Unknown Sources, choose **Sign in with Meta** and use the account that owns your Quest games.
   Let your browser open Unknown Sources, or paste the `oculus://` address it shows into Unknown Sources.
3. Pick a game in your library and choose **Install**.
4. Start your headset's runtime, then choose **Play**.

### Games from somewhere else

The **Import** page adds games that aren't in your Meta library:

- **From a headset:** connect a Quest with developer mode on (USB, or Wi-Fi debugging) and choose **Scan headset**. Nothing on the headset is changed.
- **From this computer:** choose or drop an APK, a ZIP, or a folder with the APK and its data.

An imported development build or an app from another store has no Meta listing to sign in against; turn on **dev identity** for it (see above).

### Play from Steam

Turn on **Add games to Steam** in Settings. Installed games appear in Steam and SteamVR the next time Steam starts.

### Mods

Mods that replace a game's expansion file (OBB), such as RE4 VR Definitive Edition, go in the game's mods folder: open the game in your library and choose **Open folder** next to **Mods**, then put the mod's file there under the same name as the installed file (for example `main.203.com.Armature.VR4.obb`). It is used from the next launch; your installation is not changed, and deleting the file goes back to the original.

### Mixed reality (passthrough)

Games that use Quest passthrough show your surroundings when your VR runtime or
headset can: through the runtime's own passthrough (`XR_FB_passthrough` or
`XR_HTC_passthrough`), its see-through blend mode, the headset's cameras through
SteamVR, or (for now) the Steam Link native passthrough companion. A color key
for streaming tools that key a color can be chosen instead. It is on by default;
**Settings → Runtime → Passthrough (mixed reality)** keeps every game in VR. See [Mixed Reality](https://github.com/Villagers654/Venture/wiki/Mixed-Reality) on the upstream wiki for known setups.

### Something wrong?

If a game crashes, click **Report issue** on the banner that appears. Otherwise, use **Upload debug report** in Settings. Either way, the launcher collects the launcher and game logs from your last launch into one debug report, uploads it as an encrypted paste on a PrivateBin server (the key stays in the link, so only people you give it to can read it) that expires after 30 days, and gives you a link to copy. If the upload fails, attach the report file instead (**Show file**). The report starts with what happened in the last run and its likely cause; `venture-cli report [GAME] --upload` writes the same from a terminal.

[Open an issue](https://github.com/DeliciousMeatPop/Unknown-Sources/issues/new/choose) with the game, what happened, how to make it happen again and the debug report link. To watch a game's output live, turn on **Show runtime console** in Settings. Problems that also happen in upstream Venture belong [upstream](https://github.com/Villagers654/Venture/issues).

### Build (Windows)

```sh
python tools/bootstrap.py --jdk --angle      # pinned toolchain, JDK and ANGLE into .deps/
.deps/cmake/bin/cmake --preset windows-release
.deps/cmake/bin/cmake --build --preset windows-release
```

### Build (Linux)

```sh
python3 tools/bootstrap.py --jdk             # pinned CMake, Ninja and JDK into .deps/
.deps/cmake/bin/cmake --preset linux-release
.deps/cmake/bin/cmake --build --preset linux-release
```

## License

Unknown Sources, like upstream Venture, is licensed under GPL-3.0-or-later: see [LICENSE](LICENSE).

It's built on other people's work, and we're grateful for it. Code from these projects is used under their own licenses, kept in [LICENSES/](LICENSES):

| License | Whose code |
|---|---|
| [GPL-3.0-or-later](LICENSE) | [Eden](https://eden-emu.dev/)'s fork of Dynarmic, by the Eden Emulator Project |
| [0BSD](LICENSES/0BSD.txt) | [Dynarmic](https://github.com/merryhime/dynarmic), by merryhime (MerryMage) and its contributors |
| [MIT](LICENSES/MIT.txt) | [musl](https://musl.libc.org/), by Rich Felker et al. |
| [LGPL-2.1](LICENSES/LGPL-2.1.txt) | [FFmpeg](https://ffmpeg.org/), by the FFmpeg developers |
| [BSD-2-Clause](LICENSES/dav1d.txt) | [dav1d](https://code.videolan.org/videolan/dav1d), by VideoLAN and the dav1d authors, built into FFmpeg for AV1 software decoding |
| [MIT](LICENSES/nv-codec-headers.txt) | [nv-codec-headers](https://github.com/FFmpeg/nv-codec-headers), used by FFmpeg for NVIDIA hardware decoding |
| [MIT](LICENSES/libva.txt) | [libva](https://github.com/intel/libva) headers for Linux hardware decoding |
| [Apache-2.0](LICENSES/Apache-2.0.txt) | [layoutlib](https://developer.android.com/studio), from the Android Open Source Project (Android Studio's layout renderer), with the [Android framework](https://source.android.com/) code it is built from |
| [BSD-3-Clause](LICENSES/BSD-3-Clause.txt) | [Skia](https://skia.org/), by Google and the Skia authors, inside layoutlib's native library (its other components' licenses ship beside it in `layoutlib/licenses`) |

Thanks to the Eden and Dynarmic contributors, yuzu, Citra, Dolphin and the Android Open Source Project. Thanks also to AXRB for pioneering Quest emulation on PC VR.

Thank you to [SignPath.io](https://about.signpath.io/) and the [SignPath Foundation](https://signpath.org/) for providing free code signing for Venture’s Windows releases. [Code signing policy](https://venture-emu.org/code-signing/)

Venture is built by Villagers654 and its contributors. Unknown Sources, the fork, is maintained by DeliciousMeatPop and is not endorsed by the Venture project. Neither is affiliated with Meta; see [DISCLAIMER.md](DISCLAIMER.md).

## Star history

<a href="https://www.star-history.com/?type=date&repos=DeliciousMeatPop%2FUnknown-Sources">
 <picture>
   <source media="(prefers-color-scheme: dark)" srcset="https://api.star-history.com/chart?repos=DeliciousMeatPop/Unknown-Sources&type=date&theme=dark&legend=top-left" />
   <source media="(prefers-color-scheme: light)" srcset="https://api.star-history.com/chart?repos=DeliciousMeatPop/Unknown-Sources&type=date&legend=top-left" />
   <img alt="Star History Chart" src="https://api.star-history.com/chart?repos=DeliciousMeatPop/Unknown-Sources&type=date&legend=top-left" />
 </picture>
</a>

## Dev identity disclaimer

Dev identity exists so that developers can test their own apps, and so that software distributed outside the Meta store can run, without a Meta account. **Use it only for:**

- applications you wrote or have the rights to test, and
- software that is not distributed through the Meta store and that you are permitted to run.

**Do not use it to run, test or distribute games or other software you have not purchased or are not licensed to use.** It is not a way around ownership, entitlement or licence checks for store titles, and the maintainers do not support or condone that use. Apps you have not opted in are unaffected and keep the normal Meta checks.

This software is provided "as is", without warranty of any kind, express or implied, including merchantability, fitness for a particular purpose and non-infringement, as set out in the [GPL-3.0-or-later](LICENSE). To the fullest extent permitted by law, the authors, maintainers and contributors of Unknown Sources and of upstream Venture are not liable for any claim, damages or other liability arising from the use or misuse of this software or of dev identity, including violations of law, platform terms of service or software licences, or loss of accounts or access. You alone are responsible for how you use it and for complying with the laws and terms that apply to you. This section is not legal advice. Neither Unknown Sources nor Venture is affiliated with or endorsed by Meta, Valve or any game publisher; see also [DISCLAIMER.md](DISCLAIMER.md).
