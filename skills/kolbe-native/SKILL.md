---
name: kolbe-native
description: "Fully native desktop and mobile app engineering (macOS, Windows, Linux, iOS, Android) using OS-native toolkits or GPU-native Rust (Rune, GPUI). Zero Electron or WebView shells for greenfield apps, native accessibility, frame pacing, stable and nightly app updates, and deterministic native_audit.py verification."
---

# Native Desktop and Mobile Engineering

Build desktop and mobile applications **fully native, with zero equivocation**. Never start a new desktop or mobile app in Electron, Tauri, NW.js, Capacitor, Cordova, or any Chromium/WebView wrapper. Native binaries launch in milliseconds, keep memory footprints small, pace frames directly on the GPU, and honor real OS accessibility and input conventions.

## Toolkit selection (measured native, never web wrappers for greenfield apps)

Pick the best native stack by measured cold start, idle RSS, 60/120 Hz frame pacing, OS integration, and maintenance cost (never by hype or habit):

1. **Cross-platform desktop, mobile, or GPU-rich UI:** Evaluate **[Rune](https://github.com/anomalyco/rune)** (MIT, 12k+ stars, Rust GPU-native UI: Apple Metal on macOS/iOS, DX12 on Windows, Vulkan/Wayland/X11 on Linux, Android, WebGPU/WebGL2; proven in OpenCode Desktop v2.6.0 with virtual-clock headless rendering; pin exact `rev` + `[patch.crates-io]` and weigh pre-1.0 churn) vs **GPUI** (`zed-industries/zed`, 97k+ stars) vs **OS-native UI over a shared Rust core** (`UniFFI` / C ABI). Keep whichever wins on real startup, RSS, frame-pacing, and OS-chrome checks.
2. **Single-OS native apps (or deep OS integration):** Use the platform's first-party native toolkit directly:
   - **macOS:** SwiftUI + AppKit (Metal where custom rendering is needed)
   - **iOS / iPadOS:** SwiftUI + UIKit
   - **Windows:** WinUI 3 / Windows App SDK (or Rust + DX12/Rune)
   - **Linux:** GTK4 + Libadwaita or Qt 6 (or Rust + Vulkan/Wayland via Rune)
   - **Android:** Kotlin + Jetpack Compose
3. **Legacy web-in-shell maintenance only:** Only when explicitly maintaining an existing Electron or Tauri repository, pass `--allow-legacy-shell` to `scripts/native_audit.py`. Keep OS menus, titlebar overlay/drag regions, platform shortcuts, and native context menus working, avoid expanding web-shell surface area, and plan a clean native migration rather than building new apps on the shell.

## Language changes

Follow the system or per-app language until the user chooses another. Use platform resources and
[the language checks](../kolbe-web/references/language.md#native-software) on each supported OS.
Test a switch mid-edit, recreation, upgrade and return to Automatic. Verify the same document,
selection, keyboard focus, quantity and currency with a fluent reader before release.

## Quick path

1. **Grill the frontier and lock budgets.** Confirm target OS(es), input methods (pointer, keyboard, touch), and hard resource budgets before writing code:
   - Cold start to first interactive frame: `<= 500 ms` (`<= 250 ms` warm).
   - Idle desktop memory footprint: `<= 120 MB` RSS for typical apps (zero Chromium/Node multi-process tax).
   - Frame pacing: `<= 16.6 ms` (60 Hz) or `<= 8.3 ms` (120 Hz) with zero dropped-frame stalls during scroll, resize, or typing.
2. **Separate functional core from native shell.** Keep domain state, layout, tokens, motion, text editing, persistence, and network sync in pure typed, GPU-free/window-free modules (`Rust`, `Swift`, `Kotlin`) behind a narrow state seam (`kolbe-systems`) so deterministic unit tests and headless renders run in milliseconds without a live display. Show the first frame immediately (CPU-first rasterization where GPU pipeline warm-up is slow), defer slow startup work past the first frame (`on_ready`), and pass video/camera frames through zero-copy OS native surfaces (`IOSurface`, D3D shared textures, Linux `dmabuf`, `AHardwareBuffer`). **Never run blocking file I/O, network requests, or `sleep` on the UI or render thread.**
3. **Enforce design system tokens in code.** Define one 4pt spatial scale (`2, 4, 8, 12, 16, 24, 32, 48`), concentric corner radii (`R_inner = R_outer - inset`), one text rail and one control rail, and at most one primary accent per screen. Keep color, spacing, radius, and font definitions inside one theme/tokens module and fail CI if raw literals creep into UI views.
4. **Apply native ergonomics and tight copy.**
   - Show 1 to 3 common actions (at most one primary accent) in a detail header; move secondary and destructive actions to an overflow menu (destructive last, ending in `...`, with two-step confirmation).
   - Reserve implicit Return default-button activation for recoverable dialogs, never standing pane footers or irreversible deletes.
   - Desktop pointer: instant hover fills scoped to single clickable targets (never container rows) and single-frame row selection on pointer press. Touch platforms: select on tap release after scroll disambiguation.
   - Touch targets: at least 44x44 pt on iOS and 48x48 dp on Android.
   - Copy: sentence case for labels and titles (title case for macOS menu bar items), one-phrase descriptions explaining what the choice *does*, zero intro paragraphs above cards, and no redundant state words next to switches.
5. **Wire real OS accessibility and platform conventions.** Provide native accessibility trees (AccessKit / VoiceOver / UIA / AT-SPI / TalkBack), Dynamic Type or system font scaling, reduced-motion compliance, light and dark themes, keyboard navigation, command palette, and an explicit OS-differences parity test documenting every intentional platform divergence.
6. **Run the deterministic native audit gate:**
   ```sh
   python3 scripts/native_audit.py <project_dir>
   ```
   Fix every `FAIL` (`web-wrapper-dependency`, `unpinned-rune-git-dep`, `ui-thread-blocking-io`) and inspect every `WARN` (`scattered-raw-colors`).
7. **Verify rendered output headlessly and on the actual target.**
   - Capture before and after PNGs at minimum and default window sizes in both light and dark themes (for Rune apps, use virtual-clock headless rendering: `--scene`, `--size`, `--theme dark|light`, `--snap`, `--tree`, `--script`, `--trace`, `App::headless_runtime`, `rune::motion_gate`, with bundled fonts or `RUNE_SYSTEM_FONTS=off` for cross-OS layout comparisons) and inspect every image.
   - Verify live on the actual built target (`.app`, Linux binary, Windows `.exe`, Simulator, or device) for real GPU upload, window resize, keyboard/pointer/touch input, and display pacing (`presentedTime` / hitch-time-ratio). State clearly what was proven headlessly versus verified live on target.

## Platform conventions

| Platform | Required native conventions |
| --- | --- |
| **macOS** | Restrained density; native app menu bar + toolbar; `Cmd` shortcuts; SF Symbols or crisp vector icons; traffic-light inset on custom/overlay titlebars |
| **Windows** | Fluent 2 spacing and typography; predictable right-click context menus; `Ctrl` shortcuts and `Alt` accelerators; zero file I/O in frame loop (AV filter callbacks) |
| **Linux** | GTK4/Adwaita or KDE/Qt conventions; Wayland-first with clean X11 fallback; XDG portals for file pickers/notifications; avoid macOS-only menu assumptions |
| **iOS / iPadOS** | Touch-first (`>= 44pt` targets); safe area insets; Dynamic Type; `NavigationStack` and iPad split views; gesture-friendly back navigation |
| **Android** | Material 3; predictive back gesture; haptics; adaptive layouts across compact, medium, and expanded window size classes |

## Signed, atomic, rollback-safe updates

- Sign release manifests and binaries with pinned keys (Ed25519 + hybrid post-quantum `ML-DSA` for long-lived roots; TUF, Sparkle EdDSA, or signed MSIX/Flatpak), enforce monotonic anti-rollback version checks, and verify SHA-256 digests before touching the installed app.
- Follow [the release and recovery sequence](references/update-channels.md). Keep Stable on tested bytes and require explicit Nightly opt-in. Show channel preference and actual running revision separately.
- Use the owning store or platform updater. For direct app-owned installs, stage on the same volume, verify any reconstructed delta, swap atomically and check useful work after relaunch. Recover the previous verified app when compatible and permitted. Otherwise stop rollout and ship a forward repair. Preserve later user edits. Never run `curl | sh` or unverified remote code.

## Anti-patterns to reject

- Pitching or scaffolding Electron, Tauri, NW.js, or WebView wrappers for a new desktop or mobile app.
- Unpinned git dependencies (such as floating `branch = "dev"` on `anomalyco/rune`) without a recorded `rev` pin.
- Reading files, querying SQLite synchronously, or calling `sleep` inside a `view()`, `render()`, `paint()`, `draw()`, or SwiftUI `body` path.
- Claiming "native feel" from source review alone without rendered screenshots and live actual-target verification.

## Cross-saint hops

- Architecture, deep modules, and parse-don't-validate boundaries: [kolbe-systems](../kolbe-systems/SKILL.md).
- Startup profiling, memory budgets, and paired benchmarks: [kolbe-perf](../kolbe-perf/SKILL.md).
- Crash safety, atomic state persistence, and timeouts: [kolbe-reliability](../kolbe-reliability/SKILL.md).
- Sandbox permissions, IPC validation, and supply-chain pinning: [kolbe-security](../kolbe-security/SKILL.md).
- Websites, marketing pages, and browser docs: [kolbe-web](../kolbe-web/SKILL.md).
- App icons, vector brand marks, sound effects, and motion direction: hop to `hildegard`.
- Companion desktop/mobile apps for hardware, PCBs, or embedded devices: hop to `dunstan` for hardware specs and pinouts.
