# Live image

UNVERIFIED: GitHub build, image contents, boot and X11 on hardware.
There is no disk installer. The live root account has no password.
Keep the test machine offline.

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
qemu-system-x86_64 -m 4096 -nic none -boot order=d -cdrom ./syntaxos-*.iso
```

## Ventoy

Use a USB drive that already runs Ventoy. Copy the verified ISO onto
the data partition. Eject it. Boot the USB drive and select the ISO.

## Live console

Log in as root. Leave the password blank.

```sh
syntax-check
syntax-rt status
startx
```

Super+Enter opens xterm. Super+Shift+E exits i3.
