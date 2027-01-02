#!/bin/sh
# Assemble a fresh profile from the checkout and an official Archiso baseline.
set -eu
[ "$#" -eq 2 ] || { echo 'usage: stage.sh BASELINE NEW_PROFILE' >&2; exit 2; }
base=$1
stage=$2
root=$stage/airootfs
umask 022
mkdir "$stage"
mkdir -p "$root/etc"
cp archiso/profiledef.sh archiso/packages.x86_64 archiso/pacman.conf "$stage/"
cp -a "$base/syslinux" "$base/grub" "$stage/"
cp -a "$base/airootfs/etc/mkinitcpio.conf.d" "$base/airootfs/etc/shadow" "$root/etc/"
ln -s /usr/share/zoneinfo/UTC "$root/etc/localtime"
printf '%s\n' syntaxos > "$root/etc/hostname"
printf '%s\n' LANG=C.UTF-8 > "$root/etc/locale.conf"
printf '%s\n' KEYMAP=us > "$root/etc/vconsole.conf"

for exe in syntax-rt syntax-theme syntax-check syntax-ctl; do
    install -Dm755 "daemon/target/release/$exe" "$root/usr/bin/$exe"
done
for exe in syntax-maint syntax-x11-session syntax-menu syntax-wallpaper syntax-install; do
    install -Dm755 "scripts/$exe" "$root/usr/bin/$exe"
done
install -Dm644 packaging/system/syntax-rt.sysusers "$root/usr/lib/sysusers.d/syntax-rt.conf"
install -Dm644 packaging/system/syntax-rt.tmpfiles "$root/usr/lib/tmpfiles.d/syntax-rt.conf"
install -Dm644 packaging/system/zram-generator.conf "$root/etc/systemd/zram-generator.conf"
install -Dm644 ui/i3/syntax-ctl.desktop "$root/usr/share/applications/syntax-ctl.desktop"
install -Dm644 docs/upstream.md "$root/usr/share/licenses/syntax-rt/upstream.md"
# Leave the draft CPU permission service out of the live image.
for home in "$root/root" "$root/etc/skel"; do
    install -Dm644 ui/i3/config "$home/.config/i3/config"
    printf '%s\n' '#!/bin/sh' 'exec /usr/bin/syntax-x11-session' > "$home/.xinitrc"
    chmod 0755 "$home/.xinitrc"
done
# Resolve shared libraries and check the staged tools before ISO creation.
"$root/usr/bin/syntax-rt" status
"$root/usr/bin/syntax-check"
"$root/usr/bin/syntax-ctl" quit
