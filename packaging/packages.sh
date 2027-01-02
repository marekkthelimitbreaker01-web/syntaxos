#!/usr/bin/env bash
# Only in the disposable packages.yml Arch container. Never install AUR packages.
set -euo pipefail
[[ -f /src/.github/workflows/packages.yml && -d /out && -f /etc/arch-release ]]
case $TARGET in
    base) deps=(rust python libgcc systemd) ;;
    kernel) deps=(bc binutils bison clang cpio flex gettext libelf lld llvm openssl pahole perl python tar xz zstd kmod mkinitcpio) ;;
    legacy) deps=(linux-lts linux-lts-headers dkms libglvnd xorg-server egl-wayland
                  git inetutils jansson gtk3 libxv libvdpau libxext zlib) ;;
    *) exit 2 ;;
esac
pacman -Syu --needed --noconfirm base-devel curl git libarchive tar util-linux "${deps[@]}"
pacman -Si extra/scx-scheds
useradd -m builder
work=/home/builder
dest=$work/packages
install -d -o builder -g builder "$dest"

build_pkg() (
    cd "$1"
    chown -R builder:builder .
    runuser -u builder -- env SYNTAXOS_ROOT=/src PKGDEST="$dest" \
        SYNTAX_SCHED="$SYNTAX_SCHED" SYNTAX_MARCH="$SYNTAX_MARCH" makepkg --noconfirm
)
snapshot() {
    local name=$1 rev=$2 digest=$3
    curl -fsSL "https://aur.archlinux.org/cgit/aur.git/snapshot/$name.tar.gz?id=$rev" -o "$work/$name.tar.gz"
    echo "$digest  $work/$name.tar.gz" | sha256sum -c -
    mkdir "$work/$name"
    tar -xzf "$work/$name.tar.gz" --strip-components=1 -C "$work/$name"
}

case $TARGET in
    base)
        for name in syntax-rt syntax-settings; do
            cp -R "/src/packaging/$name" "$work/"
            build_pkg "$work/$name"
        done ;;
    kernel)
        cp -R /src/pkgbuilds/linux-syntax "$work/"
        build_pkg "$work/linux-syntax" ;;
    legacy)
        snapshot nvidia-390xx-utils 777edd19e80cffb6ca1fcce6fc2a6931f60cffc8 1c1e6b71699b36d80a01be5d431b1f7cacbe29253a763a3958c4cc9f246c8cb2
        snapshot nvidia-390xx-settings 6104269b087751509b904d9282be28440e514c9e 626b0e02a0a479dc63bf6440de7e4608d7d30f98daebed1000654e845443b75d
        diff=/src/pkgbuilds/nvidia-390xx/settings-gtk3.patch
        cat "$diff"
        patch -F0 -d "$work/nvidia-390xx-settings" -p1 < "$diff"
        build_pkg "$work/nvidia-390xx-utils"
        build_pkg "$work/nvidia-390xx-settings"
        headers=(/usr/lib/modules/*-lts/build/Makefile)
        [[ ${#headers[@]} == 1 && -f ${headers[0]} ]]
        rel=${headers[0]%/build/Makefile}
        runuser -u builder -- bsdtar -xf "$dest"/nvidia-390xx-dkms-*.pkg.tar.zst -C "$work" usr/src/nvidia-390.157
        dkms add "$work/usr/src/nvidia-390.157"
        dkms build nvidia/390.157 -k "${rel##*/}"
        pacman -Q linux-lts linux-lts-headers ;;
esac

cd "$dest"
repo-add "syntax-$TARGET.db.tar.gz" ./*.pkg.tar.zst
cp ./*.pkg.tar.zst "syntax-$TARGET.db.tar.gz" "syntax-$TARGET.db" "syntax-$TARGET.files.tar.gz" /out/
