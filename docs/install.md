# Live image

UNVERIFIED: M7 boot, physical GPUs and disk installation.
The live image has a passwordless root console. Use an isolated network.

## GitHub Actions

1. Open Actions → SyntaxOS draft → Run workflow.
2. Select a trusted branch. Enable Build live ISO draft. Run the workflow.
3. After both jobs pass, download syntaxos-live-draft under Artifacts.
4. Extract the archive. Open a terminal in the directory with one ISO and SHA256SUMS.

```sh
sha256sum -c SHA256SUMS
```

Stop if verification fails.

## QEMU

```sh
qemu-system-x86_64 -m 4096 -vga virtio -nic none -boot order=d -cdrom ./syntaxos-*.iso
```

For XFCE, use `-m 2048` and select the X11 session in SDDM.
These are VM allocations. Idle memory has not been measured.

## Ventoy

Use a USB drive that already runs Ventoy. Copy the verified ISO onto
the data partition. Eject it. Boot the USB drive and select the ISO.

## Sessions

The live image signs in as `live`. Log out to change sessions in SDDM.
Plasma uses Wayland. Fermi and Kepler default to XFCE on X11.
The boot GPU takes priority on mixed systems. SDDM remembers later choices.
No proprietary legacy driver is bundled.

## Installer

Install SyntaxOS opens a dry run. Disk writes require a root terminal,
a whole disk and matching wipe confirmation. No disk is selected by default.
The target uses UEFI, Limine and Btrfs. Set user and root passwords.
`--no-password` locks both accounts.

## Theme

Open SyntaxOS Control → Theme. Choose slate, graphite or paper.
The Plasma panel layout applies on first login.
