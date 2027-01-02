#!/usr/bin/env bash
iso_name="syntaxos"
iso_label="SYNTAXOS"
iso_publisher="SyntaxOS"
iso_application="SyntaxOS Live"
iso_version="$(date -u --date="@${SOURCE_DATE_EPOCH:-$(date +%s)}" +%Y.%m.%d)"
install_dir="arch"
arch="x86_64"
buildmodes=('iso')
bootmodes=('bios.syslinux' 'uefi.grub')
pacman_conf="pacman.conf"
airootfs_image_type="squashfs"
file_permissions=(
    ["/etc/shadow"]="0:0:400"
    ["/root"]="0:0:750"
    ["/root/.xinitrc"]="0:0:755"
    ["/etc/skel/.xinitrc"]="0:0:755"
    ["/usr/bin/syntax-rt"]="0:0:755"
    ["/usr/bin/syntax-theme"]="0:0:755"
    ["/usr/bin/syntax-ctl"]="0:0:755"
    ["/usr/bin/syntax-check"]="0:0:755"
    ["/usr/bin/syntax-menu"]="0:0:755"
    ["/usr/bin/syntax-wallpaper"]="0:0:755"
    ["/usr/bin/syntax-install"]="0:0:755"
    ["/usr/bin/syntax-maint"]="0:0:755"
    ["/usr/bin/syntax-x11-session"]="0:0:755"
)
