# SyntaxOS

Arch Linux for gaming. Live image draft.

## Tested locally

- Rust tools build. CPU recovery tests use mock policies.
- The staging script copies six executables and the X11 session.
- i3 parses all three themes. Session tests use mock X11 commands.

```sh
syntax-check
syntax-rt status
syntax-maint --dry-run
```

Super+Space or Super+d opens apps. Super+m opens controls.

## GPU targets

| GPU | Target |
| --- | --- |
| GT 610 GF119 | linux-lts, nvidia-390xx, X11, i3. No Vulkan. Never set nvidia-drm.fbdev=1. |
| HD 4600 | hasvk. Test DXVK 1.10.3 or Proton-Sarek per game. |
| NVIDIA Turing through Blackwell | nvidia-open-dkms, Hyprland |
| Modern AMD | RADV, Hyprland |

UNVERIFIED: driver compatibility, real GPU performance and Hyprland. The live
draft ships the standard Arch kernel and Mesa. No AUR driver is bundled.

## Source

[Settings and PCI audit](upstream.md). Remaining source audits

- CachyOS/linux-cachyos
- CachyOS/kernel-patches
- CachyOS/CachyOS-PKGBUILDS

[Build and test](install.md)
