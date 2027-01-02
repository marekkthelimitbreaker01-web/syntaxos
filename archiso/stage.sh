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
for exe in syntax-bench syntax-maint syntax-x11-session syntax-menu syntax-wallpaper syntax-install syntax-terminal syntax-desktop-theme syntax-session; do
    install -Dm755 "scripts/$exe" "$root/usr/bin/$exe"
done
install -Dm644 bench/ab_bench.py "$root/usr/share/syntaxos/bench/ab_bench.py"
install -Dm644 packaging/system/syntax-rt.sysusers "$root/usr/lib/sysusers.d/syntax-rt.conf"
install -Dm644 packaging/system/syntax-rt.tmpfiles "$root/usr/lib/tmpfiles.d/syntax-rt.conf"
install -Dm644 packaging/system/zram-generator.conf "$root/etc/systemd/zram-generator.conf"
install -Dm644 ui/applications/syntax-ctl.desktop "$root/usr/share/applications/syntax-ctl.desktop"
install -Dm644 docs/upstream.md "$root/usr/share/licenses/syntax-rt/upstream.md"
install -Dm644 ui/applications/syntax-install.desktop "$root/usr/share/applications/syntax-install.desktop"
share=$root/usr/share
install -d "$share/plasma/look-and-feel" "$share/color-schemes"
if [ -n "$(find ui/plasma/look-and-feel -type l -print)" ]; then exit 1; fi
cp -R ui/plasma/look-and-feel/. "$share/plasma/look-and-feel/"
install -m644 ui/plasma/color-schemes/*.colors "$share/color-schemes/"
for css in ui/xfce/*.css; do
    name=${css##*/}
    install -Dm644 "$css" "$share/themes/${name%.css}/gtk-3.0/gtk.css"
done
render=$(mktemp -d)
HOME=$render XDG_CONFIG_HOME=$render/config "$root/usr/bin/syntax-theme" apply slate --out "$render/out"
install -Dm644 "$render/out/wallpaper.png" "$share/backgrounds/syntaxos/slate.png"
install -Dm644 ui/sddm/10-syntax.conf "$root/etc/sddm.conf.d/10-syntax.conf"
install -Dm644 ui/sddm/theme.conf.user "$share/sddm/themes/breeze/theme.conf.user"
units=$root/etc/systemd/system
install -Dm644 ui/sddm/session.conf "$units/sddm.service.d/session.conf"
mkdir -p "$units/multi-user.target.wants"
ln -s /usr/lib/systemd/system/NetworkManager.service "$units/multi-user.target.wants/NetworkManager.service"
ln -s /usr/lib/systemd/system/sddm.service "$units/display-manager.service"
# Leave the draft CPU permission service out of the live image.
for home in "$root/root" "$root/etc/skel"; do
    cfg=$home/.config
    install -d "$cfg/xfce4/xfconf/xfce-perchannel-xml"
    install -m644 ui/xfce/*.xml "$cfg/xfce4/xfconf/xfce-perchannel-xml/"
    install -Dm644 ui/xfce/syntax-backdrop.desktop "$cfg/autostart/syntax-backdrop.desktop"
    install -m644 ui/plasma/kdeglobals ui/plasma/kwinrc "$cfg/"
    install -Dm644 ui/i3/config "$home/.config/i3/config"
    printf '%s\n' '#!/bin/sh' 'exec /usr/bin/syntax-x11-session' > "$home/.xinitrc"
    chmod 0755 "$home/.xinitrc"
done
# Resolve shared libraries and check the staged tools before ISO creation.
"$root/usr/bin/syntax-rt" status
"$root/usr/bin/syntax-check"
"$root/usr/bin/syntax-ctl" quit
