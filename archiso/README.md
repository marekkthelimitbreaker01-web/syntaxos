# SyntaxOS live draft

Use the manual GitHub Actions job. It builds the Rust tools, stages the
official Archiso baseline boot files and checks the image before upload.
The live root console has no password. Isolate the network.

SDDM starts Plasma Wayland or XFCE X11. The live account is temporary.
The CPU permission service is omitted. No AUR drivers or CachyOS mirrors.

UNVERIFIED: CI build, ISO readback, BIOS/UEFI boot, X11, offline installation,
Limine on the installed system, Btrfs rollback and physical GPU support.

[Build and test](../docs/install.md)
