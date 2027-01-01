# SyntaxOS

Original project files are GPL-3.0-or-later except daemon/ (GPL-3.0-only).
Keep upstream licenses and copyright notices intact.
Stop after Milestone 4 until reviewed. Keep reports short. Paste raw checks.
Check local files, tools or upstream docs first. Flag unknowns UNVERIFIED:
and leave them inactive. Reject placebo claims. Never format disks or install
AUR packages before showing PKGBUILD diffs. Heavy builds only on GitHub Actions.

## Base

Offline Archiso, Limine, Btrfs zstd:1, 3–5 snapshots on small disks, zstd ZRAM
for <=8 GB, 4 GB minimum, 500–700 MB idle target. Canary updates, rollback,
paccache and pacdiff. Detect CPU at install. Baseline x86-64 unless verified
v3/v4/znver4. No CachyOS binaries or mirrors. Audit GPL eligibility per file
in linux-cachyos, kernel-patches, CachyOS-Settings, chwd and CachyOS-PKGBUILDS.
Fork eligible source only. Preserve notices, remove branding, publish changes.

## Hardware targets (UNVERIFIED: audit branch support and package names before use)

i5-4570, 8 GB DDR3, 110 GB. Active GF119 GT 610 uses i3/X11, LTS + 390xx
DKMS, matching utils/lib32/settings. No Vulkan, Wayland or NVIDIA DRM fbdev
on that profile. Reprobe after switching to HD 4600. Test hasvk, DXVK 1.10.3
and Proton-Sarek. Extend chwd for AMD RADV, Kepler 470xx X11, Maxwell/Pascal
580xx, Turing through Blackwell open DKMS with matching libraries, settings
and VA-API. No Wayland-only clients on i3/X11.

## Measurements

Rust only for syntax-rt, syntax-theme, preflight, bench gate and optional
sched_ext control. eBPF C hot path. Keep upstream cores. M1 comparator uses
stdlib Python. Check /usr/lib/sysctl.d/70-cachyos-settings.conf first. Avoid
duplicate split-lock, watchdog, swappiness, timer, ThinLTO, NTSYNC and sched_ext
settings. Never overlap ananicy-cpp and GameMode. No silent mitigation or ASPM
changes. Test one tweak per commit against stock CachyOS. Warm caches, record
hashed per-frame MangoHud ABBA logs >=60s each. Require repeatable >=1.5% gain
and <=0.5% loss elsewhere. Revert failures. Measure latency and update safety
separately. No performance claims from synthetic runs.

Prioritize reversible EPP/governor, one runtime, topology and game scheduler
tests, full/lazy preemption, cache budgets, GPU pinning, gamescope, then updates.
CI optimization only for kernel, Mesa, DXVK, vkd3d-proton, Proton, Wine,
gamescope. Validate CPU targets and profiles first.

## UI

Hyprland 0.57+ Lua only, themed i3 fallback, optional KDE. Quickshell Qt6/QML,
Foot and Fuzzel on Wayland. No Electron, Chromium or Node. Slate default,
graphite and paper. Matte 96–100%, 1px border, 4px radius (0 low-spec),
26px bar, linear 80–120ms, IBM Plex Sans and JetBrains Mono tabular numbers,
14–16px monochrome strokes. No gradients, glow, pills, emoji or bounce.
Fullscreen games hide chrome and effects, request direct scanout when supported.
Single-word labels. Home only SyntaxOS, “Arch Linux for gaming.”, screenshot,
Download, SHA256, Source and Docs.
