"""Source the installer with both hooks replaced. No real block access."""
from pathlib import Path
from tempfile import TemporaryDirectory
import subprocess as sp
import shutil

uuid = "12345678-1234-4321-aaaa-123456789abc"
harness = r'''
source scripts/syntax-install
tmp=$1 scenario=$2
shift 2
media=$tmp/media
efi=$tmp/BOOTX64.EFI
probe() {
    case $1 in
      canonical) if [[ $scenario == alias ]]; then echo /dev/other; else echo "$2"; fi ;;
      identity)
        if [[ $scenario == partition ]]; then echo 'part 0 8:1'
        elif [[ $scenario == changed && -n $initial ]]; then echo 'disk 0 9:0'
        elif [[ $dest == /dev/loop* ]]; then echo 'loop 0 8:0'
        else echo 'disk 0 8:0'; fi ;;
      tree)
        echo "$dest disk 8:0"
        case $scenario in
          mounted) echo "$dest-part part 8:1 /home" ;;
          holder) echo '/dev/mapper/inuse crypt 8:1' ;;
          live|root) echo "$dest-part part 8:1" ;;
        esac ;;
      live) if [[ $scenario == live ]]; then echo 8:1; else echo 11:0; fi ;;
      root) if [[ $scenario == root ]]; then echo 8:1; else echo 0:42; fi ;;
      parent) if [[ $scenario == wrong-parent ]]; then echo other; else echo "${dest##*/}"; fi ;;
      ready) : ;;
      firmware) [[ $scenario != fallback ]] ;;
      uuid) echo 12345678-1234-4321-aaaa-123456789abc ;;
      *) exit 81 ;;
    esac
}
run() {
    printf '%s\n' "$*" >> "$tmp/log"
    case "$1" in
      mktemp) echo "$tmp/work" ;;
      sfdisk) cat > "$tmp/table" ;;
      unsquashfs)
        if [[ $2 == -s ]]; then return; fi
        if [[ $2 == -d ]]; then
            mkdir -p "$3/boot"
            echo fallback > "$3/boot/vmlinuz-linux"
            return
        fi
        mkdir -p "$mnt/etc/"{mkinitcpio.d,mkinitcpio.conf.d,systemd/system/getty@tty1.service.d} "$mnt/usr/lib/sysusers.d"
        echo 'PRESETS=("archiso")' > "$mnt/etc/mkinitcpio.d/linux.preset"
        echo archiso > "$mnt/etc/mkinitcpio.conf.d/archiso.conf"
        echo auto > "$mnt/etc/systemd/system/getty@tty1.service.d/autologin.conf"
        if [[ $scenario != fallback ]]; then
            mkdir -p "$mnt/usr/lib/systemd/system" "$mnt/usr/bin"
            touch "$mnt/usr/lib/systemd/system/"{NetworkManager,sddm}.service
            touch "$mnt/usr/bin/visudo"
            chmod +x "$mnt/usr/bin/visudo"
        fi
        if [[ $scenario != fallback ]]; then echo group > "$mnt/usr/lib/sysusers.d/gamemode.conf"; fi ;;
      chmod)
        [[ $2 == 0440 && $3 == "$tmp/work/root/etc/sudoers.d/10-wheel" ]] || exit 86
        command "$@" ;;
      systemctl)
        [[ $2 == "--root=$mnt" && $3 == enable ]] || exit 87 ;;
      mkdir|install|unlink)
        for arg in "${@:2}"; do [[ $arg == -* || $arg == "$tmp/"* ]] || exit 80; done
        command "$@" ;;
      genfstab)
        grep -Fq "PRESETS=('default')" "$mnt/etc/mkinitcpio.d/linux.preset"
        echo mock-fstab ;;
      arch-chroot)
        if [[ $3 == mkinitcpio ]]; then
            [[ $scenario != failed ]] || return 45
            [[ -s $mnt/etc/fstab && ! -e $mnt/boot/limine.conf ]] || exit 82
            echo initramfs > "$mnt/boot/initramfs-linux.img"
        fi ;;
      efibootmgr) [[ -s $mnt/boot/limine.conf ]] ;;
      udevadm|mkfs.fat|mkfs.btrfs|mount|umount|btrfs|systemd-sysusers) : ;;
      *) exit 83 ;;
    esac
}
main "$@"
'''

with TemporaryDirectory() as directory:
    def test(case, *args, ok=False):
        tmp = Path(directory, case)
        tmp.mkdir()
        (tmp / "BOOTX64.EFI").write_text("efi")
        (tmp / "log").touch()
        image = tmp / "media/arch/x86_64/airootfs.sfs"
        image.parent.mkdir(parents=True)
        image.write_text("image")
        if case != "fallback":
            path = tmp / "media/arch/boot/x86_64/vmlinuz-linux"
            path.parent.mkdir(parents=True)
            path.write_text("linux")
        result = sp.run(["bash", "-c", harness, "fixture", tmp, case, *args],
                        capture_output=True, text=True, timeout=10)
        assert (result.returncode == 0) == ok, (case, result.returncode, result.stderr)
        log = (tmp / "log").read_text().replace(str(tmp), "TMP").splitlines()
        if case in ("default", "dry"):
            assert "Dry run" in result.stdout
        if case not in ("failed", "wrong-parent") and (not ok or case in ("default", "dry")):
            assert not any(line.startswith(("sfdisk", "mkfs", "mount", "efibootmgr")) for line in log)
        return tmp, log, result

    def args(name):
        return ["--dest", "/dev/"+name, "--confirm-wipe", name, "--no-password"]

    test("default", ok=True)
    test("dry", "--dry-run", *args("sda"), ok=True)
    test("missing", "--dest", "/dev/sda")
    test("mismatch", "--dest", "/dev/sda", "--confirm-wipe", "sdb")
    test("no-dest", "--confirm-wipe", "sda")
    test("part-path", *args("sda1"))
    for scenario in ("alias", "partition", "holder", "mounted", "live", "root", "changed"):
        test(scenario, *args("sda"))
    _, lines, _ = test("wrong-parent", *args("sda"))
    assert not any(x.startswith("mkfs") for x in lines)
    print("dry-run / confirmation / symlink / partition / holder / mounted / live / root / changed / parent PASS")

    m = "TMP/work/root"
    unwind = ["umount "+m+p for p in ("/boot", "/.snapshots", "/home", "")]
    for case, disk, suffix in [("sata", "sda", ""), ("nvme", "nvme0n1", "p"),
                               ("mmc", "mmcblk0", "p"), ("fallback", "loop7", "p")]:
        tmp, lines, _ = test(case, *args(disk), ok=True)
        root = tmp / "work/root"
        assert (tmp / "table").read_text() == "label: gpt\nsize=1GiB, type=uefi\nsize=+, type=linux\n"
        esp, data = ["/dev/"+disk+suffix+n for n in "12"]
        kernel = "TMP/work/kernel" if case == "fallback" else "TMP/media/arch/boot/x86_64"
        expected = [
            f"mkfs.fat -F 32 {esp}", f"mkfs.btrfs -f {data}",
            f"mount -o subvolid=5 {data} {m}",
            *[f"btrfs subvolume create {m}/{n}" for n in ("@", "@home", "@snapshots")],
            f"umount {m}", f"mount -o subvol=@,compress=zstd:1 {data} {m}",
            f"mount -o subvol=@home,compress=zstd:1 {data} {m}/home",
            f"mount -o subvol=@snapshots,compress=zstd:1 {data} {m}/.snapshots",
            f"unsquashfs -f -d {m} -excludes TMP/media/arch/x86_64/airootfs.sfs boot/*",
            f"mount {esp} {m}/boot", f"install -m644 {kernel}/vmlinuz-linux {m}/boot/",
            f"unlink {m}/etc/mkinitcpio.conf.d/archiso.conf",
            f"unlink {m}/etc/mkinitcpio.d/linux.preset",
            f"genfstab -U {m}", f"arch-chroot {m} mkinitcpio -P",
            f"arch-chroot {m} passwd -l root", f"arch-chroot {m} passwd -l player",
        ]
        if case == "fallback":
            expected[expected.index(f"install -m644 {kernel}/vmlinuz-linux {m}/boot/")] = f"install -m644 {kernel}/boot/vmlinuz-linux {m}/boot/"
        pos = 0
        for line in expected:
            pos = lines.index(line, pos)+1
        assert lines[-4:] == unwind
        assert not list(root.rglob("*autologin*"))
        assert "btrfs" in (root / "etc/mkinitcpio.conf.d/90-syntax.conf").read_text()
        assert '/boot/initramfs-linux.img' in (root / "etc/mkinitcpio.d/linux.preset").read_text()
        assert (root / "boot/EFI/BOOT/BOOTX64.EFI").read_text() == "efi"
        cfg = (root / "boot/limine.conf").read_text()
        assert f"root=UUID={uuid} rootflags=subvol=@ rw" in cfg and "@snapshots/" in cfg
        assert "path: boot():/vmlinuz-linux" in cfg and "module_path: boot():/initramfs-linux.img" in cfg
        assert any(x.startswith("efibootmgr ") for x in lines) == (case != "fallback")
        assert cfg.startswith("timeout: 3\n")
        rule = root / "etc/sudoers.d/10-wheel"
        assert rule.read_text() == "%wheel ALL=(ALL:ALL) ALL\n"
        assert rule.stat().st_mode & 0o777 == 0o440
        if shutil.which("visudo"):
            sp.run(["visudo", "-cf", rule], check=True)
        for unit in ("NetworkManager.service", "sddm.service"):
            assert (f"systemctl --root={m} enable {unit}" in lines) == (case != "fallback")
        assert (f"arch-chroot {m} visudo -cf /etc/sudoers.d/10-wheel" in lines) == (case != "fallback")
        groups = "-G wheel,gamemode " if case != "fallback" else "-G wheel "
        assert f"arch-chroot {m} useradd -m {groups}player" in lines
        assert all(" passwd " not in x or " passwd -l " in x for x in lines)
        print(disk, "GPT / mounts / extract / kernel / presets / fstab / initramfs / wheel / sudoers 0440 / services / Limine timeout / cleanup PASS")
    _, lines, result = test("failed", *args("sda"))
    assert result.returncode == 45 and lines[-4:] == unwind
    print("mkinitcpio failure / reverse EXIT cleanup PASS")
