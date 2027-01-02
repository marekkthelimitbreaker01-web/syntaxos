# Source audit · 2027-01-02

Local adaptations only. No binary repositories or upstream services.

- https://github.com/CachyOS/CachyOS-Settings/tree/df44b52efb3254a400d0bbb2398822c81e6c0fe6 — LICENSE.md contains GPL v3. Only the four inputs below were adapted. ISC wireless files and generators with separate notices are excluded.
- https://github.com/CachyOS/chwd/tree/5ef1c2a6f11b5055dac84dab40a71de91e8c1c86 — LICENSE and Cargo.toml, GPL-3.0-only. The profile file was reviewed only. The three device lists were adapted.
- PCI ID Project, Albert Pool, Martin Mares and contributors, pciutils/pciids pci.ids 2027.01.01, GPL v2 or later option under GPL v3.
- torvalds/linux include/drm/intel/pciids.h, Intel notice below.

## Input SHA-256 and file notices

- `usr/lib/sysctl.d/70-cachyos-settings.conf` — no license or copyright header — `9ebb349e8f82ddcec88dd4612bbe8d9a9e7dc4d0ad39f95235bacfc21103025a`
- `usr/lib/udev/rules.d/60-ioschedulers.rules` — no license or copyright header — `d4dd2a659fd283d6109ce1e12816d48b59b2d7e2d1741913f266d382e0cf3774`
- `usr/lib/udev/rules.d/20-audio-pm.rules` — no license or copyright header — `e0637e3a80fdbeef140632eabf62f865a86296d1222e4d3bdc40a9a5ca9b3b1f`
- `usr/lib/udev/audio-pm-ctl` — no license or copyright header — `4ab77d7ee655b5c321f93d1910971858356236cce8f57cc4ddd1832046ebf350`
- `ids/nvidia-390.ids` — no license or copyright header — `ef70b8bd6223d4a91baf6df7b27f1a04dc5d3740aaeb4c1f6538b42bb16b236f`
- `ids/nvidia-470.ids` — no license or copyright header — `8f5d4c89fe8c3942f58e1548324ee5c7191ad9c836efb3558e24a90f3e28fb85`
- `ids/nvidia-580.ids` — no license or copyright header — `a0508e687d9b0c8b37f4dc29eb29632bbbcae5c7f56f5e96607101e600b113b9`
- `profiles/pci/graphic_drivers/profiles.toml` — no license or copyright header — `6336d4d434212f5b45d579f35b09505909ccb23a96f59e570c16ab505fc5cf76`
- `pci.ids` — see above — `7a15bd43966c05916476978b597beaf662f2926f526cd5a4e92637ca2000562d`
- `intel` — see above — `108b0d168cf53ebda2cc2c66088054c07074fa81153b42e3133b48aac16a9cb6`

## PCI selection

Display class only. Match exact vendor and device. No wildcard fallback.
Cross-checked every legacy ID against pci.ids chip prefixes. GF Fermi uses 390xx,
GK Kepler 470xx, GM Maxwell, GP Pascal and GV Volta 580xx.
Selected TU1xx, GA10x, AD10x and GB20x graphics entries use nvidia-open.
Haswell entries intersect kernel HSW macros with pci.ids. Selected Radeon
entries from Polaris through Navi and integrated Vega/RDNA use RADV.
UNVERIFIED: complete coverage and hardware support. The map advises only.

## Optional syntax-settings

Install separately only for controlled testing. No settings in the live image.
Do not combine with another tuning package. Check existing sysctl overrides
and udev rules before enabling. Dirty ratios replace byte-based limits.

- vm.vfs_cache_pressure 50 reduces pressure to reclaim inode and directory caches.
- vm.dirty_background_ratio 3 starts background writeback earlier.
- vm.dirty_ratio 10 limits dirty memory before writers participate.
- vm.page-cluster 0 disables swap read-ahead.
- Block add/change selects an advertised scheduler on whole disks only.
  Rotating sd uses bfq, nonrotating sd/mmc uses mq-deadline, NVMe uses none.
- HDA card add and mains changes recheck AC. Save the original timeout on AC,
  disable HDA power saving and restore on battery. Unknown AC state leaves it alone.

No CPU policy, SCX, shader, ZRAM, process priority or game service overrides.
No ananicy-cpp, GameMode or game-performance. No security or watchdog changes.
UNVERIFIED: hardware effects, ABBA gains, parity, packaging and publication.

## Intel notice

```
/*
 * Copyright 2013 Intel Corporation
 * All Rights Reserved.
 *
 * Permission is hereby granted, free of charge, to any person obtaining a
 * copy of this software and associated documentation files (the
 * "Software"), to deal in the Software without restriction, including
 * without limitation the rights to use, copy, modify, merge, publish,
 * distribute, sub license, and/or sell copies of the Software, and to
 * permit persons to whom the Software is furnished to do so, subject to
 * the following conditions:
 *
 * The above copyright notice and this permission notice (including the
 * next paragraph) shall be included in all copies or substantial portions
 * of the Software.
 *
 * THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
 * IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
 * FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT.  IN NO EVENT SHALL
 * THE AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
 * LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING
 * FROM, OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER
 * DEALINGS IN THE SOFTWARE.
 */
```

## M8 kernel inputs

CachyOS/linux-cachyos @ b98f8d1bdaaa2bcac228b7693ae7a4b985dfb709
(Peter Jung, Vasiliy Stelmachenok and contributors). Repository GPL-3.0.
The recipe declares GPL-2.0-only for the Linux payload. The generated
config has no separate grant. Neither recipe nor config is copied.
It selects dynamic preemption, sched_ext and modular NTSYNC, but 300 Hz
and no LTO. The independent fragment requests 1000 Hz and ThinLTO.

```text
9e233e89027b4a5bc733461801e7c9684f0bb2209bc6c07c045749b33282017b LICENSE.md
6e90d163b9bb7c1638309df0e2f81e48e891c603a6cea7fb726f670c9490fe51 linux-cachyos/PKGBUILD
48eb5d0298fbed4823bd4d5c37a82f681c220d533dee4fcc671f51521ee5464e linux-cachyos/config
```

CachyOS/linux @ a91cac057a7b6593b1bc9766df1c0e5426d2819a
(cachyos-7.4.0-5). Linux COPYING, SPDX GPL-2.0 WITH Linux-syscall-note,
GPL version 2 only. Preserve individual source notices. Start from
x86_64_defconfig. Disable vendor defaults, local version suffixes from
git and host-specific compilation. Check the normalized config before build.
The stock ISO kernel remains unchanged.

Release SHA-256 529d5aba219a3b3541b235a80fc35b0a909222127a4ce88de23716e9ef693d26 cachyos-7.4.0-5.tar.gz

```text
fb5a425bd3b3cd6071a3a9aff9909a859e7c1158d54d32e07658398cd67eb6a0 COPYING
8780e78a1a737e127f25a65f6d95269bffd36158dc261114de7859b490bfc5aa LICENSES/preferred/GPL-2.0
9bf10318b01de60ac4621bda5ebd6e923e72708b1804bc51536d6e476c53c773 Makefile
94d69d61909f31448526ec5368ec1491dec4384f68b8d94db4f98c3b8b4fda5c arch/x86/configs/x86_64_defconfig
8c2cafcab8bde725c6f0391e735f75850a16e77b4ed2e8f109e4c38f2856cff0 arch/x86/Makefile
7a2a848d5f5cc18ac488c6b558e854ddc2c2bd539eeb4513e792a7161c59caca arch/x86/Kconfig.cpu
55b8036f120ea0b1516a45fe161a783d0c9cb09999452228d70213de47a2c07d arch/Kconfig
2d88aacef1309016ada60f233cb421fed567a83b3cd3b4d50a1b79fd47b2764b init/Kconfig
4555ebc135ef651a2115981c16b8ccb374d08fb5cfaa1519f291ccd6602e5956 kernel/Kconfig.preempt
bd5a4975077cafeaf5c6c15f2f16915f2809716df91319cf9d1669e4f2a8dc1c kernel/Kconfig.hz
5bf0a9792d2e3b0defe8be268d645238b4b4c889d821e13a6730ca33d7a1af93 lib/Kconfig.debug
d3395b4f7ad8c7c8b6ca4b9506b4198dd894ab1d6da07d6cd6cd3b23f55c06ad drivers/misc/Kconfig
11e7d8e1f048c03d12d2cf0f0bdfe9c3f3e83cb1ed563791688ef1fcc8fa8447 drivers/block/zram/Kconfig
7835b25d03f562c3fbf42ddd58ba73070e53d0f47046d3b27ee4fb69344c0026 scripts/config
d43aaa5e76a1eb4fb186f6dc0f48920183893979d809d234330258eefcb6442c scripts/kconfig/Makefile
cfd66beb0bbc027e20da0c7662e76db3b31f690d97b8f0c98e2e13adcf2cbe62 scripts/kconfig/merge_config.sh
3063335b53928dbd6358c8c456f30791a98032322f4eb4c7c6c2802be0eb28b9 scripts/Makefile.modinst
b0aa25ac5480ce0bc096efc2286ba7f9fbb87c519e53684c294fa94f7c266365 scripts/setlocalversion
```

CachyOS/kernel-patches @ cd5ed777eacadaf8b95e5ca8ed8881aba0453080.
Only the optional BORE 7.0.4 rebase is selected.
Copyright (C) 2021-2025 Masahito Suzuki <firelzrd@gmail.com>.
Signed-off-by Peter Jung <ptr1337@cachyos.org>. No separate repository
license found. GPL-2.0 basis is the original firelzrd/bore-scheduler
@ 19cfa07068e359e7c0b00fd12b1738f1416a0e5d and the GPL Linux target.
Both diffs identify b4f5e1c9723d0421d1e35a60cecb2c82d24eac36.
Added lines match ignoring whitespace. The rebase removes vendor branches.
EEVDF omits this patch. No external scheduler starts automatically.

```text
6c9002da1f726f40f4e56be2565d343e72b15c20b99f2a2edc55d0e48815ccaf 7.4/sched/0001-bore-cachy.patch
```

```text
8177f97513213526df2cf6184d8ff986c675afb514d4e68a404010521b880643 LICENSE.txt
bdcb7423edda3476a4198544d3d1e971ce7a108c704f78a4a9872a6fbe71a103 patches/stable/0001-linux7.4-rc7-bore-7.0.4.patch
```
Pre-patch files (new files are covered by the patch hash)

```text
0ea49e68dd6ef57426735843e2fcc8f8e3fae7a41c170256076d4cf010e9eb4b include/linux/sched.h
2d88aacef1309016ada60f233cb421fed567a83b3cd3b4d50a1b79fd47b2764b init/Kconfig
bd5a4975077cafeaf5c6c15f2f16915f2809716df91319cf9d1669e4f2a8dc1c kernel/Kconfig.hz
16d2ee2ff73031029af2acb533c6f0424ca54efd66d921486c298d97fd67a5a6 kernel/exit.c
a4e60cf10ea5f5bd44f444f71f92d9265e8b1a3fcc4e8dbdfa953e2d799acb8b kernel/fork.c
2346e5ca88bb8784022175957ab8cfb9d4575542da8c0861c54a73dba8941a47 kernel/futex/waitwake.c
3cfa70041beb43009fa7cc5813de88b648df9584e4bcd23a805b9318a1dce94e kernel/sched/Makefile
68ce6efa2b92e6d7f85047a9bc95426a89f2c5fc67334571537ec81e2258e61a kernel/sched/build_utility.c
284f5e853d97dba135d635bc36a941bd336e19a76bfb12ad263b0974b629d358 kernel/sched/core.c
d8dcf2709e0951b5db4e15b6a7d06351888f243cbe3a1dc441284943bb71dcb5 kernel/sched/debug.c
a42746dd38b653498ab548f6a3e8b5a3c878bb1b659609cce29062df7fd44168 kernel/sched/fair.c
ff35ae1f72811992f27eebfb066128b719015dbbabf8467ccefafde2b384551d kernel/sched/sched.h
```

UNVERIFIED: unused repository files and patches, individual license review
of the full Linux release, normalized kernel config, build, boot and hardware
coverage. This is a source recipe, not a published fork or a performance result.

## M8 optional legacy packages

Arch core linux-lts and linux-lts-headers 6.18.71-2, module tree
6.18.71-2-lts. Recheck against the installed headers on every CI run.
Cgit snapshot SHA-256 followed by individual files. Keep original credits.
No independent license is assumed for AUR packaging or local patches.

AUR nvidia-390xx-utils @ 777edd19e80cffb6ca1fcce6fc2a6931f60cffc8 

https://aur.archlinux.org/cgit/aur.git/snapshot/nvidia-390xx-utils.tar.gz?id=777edd19e80cffb6ca1fcce6fc2a6931f60cffc8

1c1e6b71699b36d80a01be5d431b1f7cacbe29253a763a3958c4cc9f246c8cb2

```text
921952f22aeedffd70ff3fbeb563fb5b52016f471562a0ea5331c0bcfd52e7aa .SRCINFO
77000d4b028716668620e8b2d5f80ae224ed7d43b927ae55225158aa11558066 PKGBUILD
c6ef988c7b3d379b62bd0000285464c85342100a4822678df174fc60597d4281 gcc-14.patch
5fd6cf3265e771f7ae0f3ccaebaf39a5354dd9ed184cc2c512ae15da6f755ff5 gcc-15.patch
6c5f5b11dbb43f40f4e2c6a2b5417f44b50cf29d16bbd091420b7e737acb6ccd kernel-4.16+-memory-encryption.patch
11585c97eca50f163e929ede4d010ba454a7efa8d119e283f3aad0f79eece084 kernel-6.10.patch
dd38b6e66e6294917b83e1a1d3bb94a507de4e52c71872a3f80cb0a94538725e kernel-6.12.patch
d05256023b9ef2b43b72f3b5102d5c57f6e08d61cf3480b10feaa2f505980a95 kernel-6.13.patch
95ba4c333a554711a1cce60a3c089ed6f515f080354af3b685fddf0bc776761f kernel-6.14.patch
e481670e24240844a159f024ae1084f8b420dd3e2173e6a1cdc4352a178a9662 kernel-6.15.patch
05dcce0044785c96074f4d0d2b4e369b0e62c03774bdb77d39cd58e63d231a12 kernel-6.17.patch
e1bba1a8b4081730998cc747beeb85f70f152cae5993048619833f24d3c9f56b kernel-6.18-nv_workqueue_flush.patch
bcad4de79047e56a55c080824d7fd9c742a69479ae887349e5bfe501725aa44b kernel-6.19.patch
a94d34cda96d443d02d992ee7962ce7c9949134b899e366fc3dafaf48bc19ebe kernel-6.2.patch
d380ee05adc4cf2aeb673b72327fe6a4b3a43f7d1bb1823084228129e31e6c59 kernel-6.3.patch
92f3cb65ee1b5d07b0a28d02424cd7ae1ad5705d407b5aa7d635da680b4c8568 kernel-6.4.patch
10e50e41aca33d26f02df2ba53512cab7d3fbc0f49c161952e67cde619104b45 kernel-6.5.patch
11917658c2f4bb1d8c1a4603b9e3844cc9be10171fb6df0e9b482c07a3a3b6aa kernel-6.6.patch
4add71eff4d4c7970a518faa4c6fbf83879c6237b082a37eb6427de4f1b95bfe kernel-6.8.patch
7255f73688a8ebc0899316d69c36d4bc38cb4f66a60fbf429ded01047bdd7d41 kernel-7.0.patch
8a2d58788bb387f0a8ab65b178a4685f4ce63d1042817c336c89e998021aaddd kernel-7.2.patch
a40d7666222ab884fda3715081614c66f2ec478c3459e216782505312f4315c1 kernel-7.3.patch
aaf9a99c1e5a1d78d6cc2d0b4f5ced001972d77af723963330eac3b2b5c9514a nvidia-390xx-utils.install
d8d1caa5d72c71c6430c2a0d9ce1a674787e9272ccce28b9d5898ca24e60a167 nvidia-390xx-utils.sysusers
4fbfd461f939f18786e79f8dba5fdb48be9f00f2ff4b1bb2f184dbce42dd6fc3 nvidia-390xx.rules
be99ff3def641bb900c2486cce96530394c5dc60548fc4642f19d3a4c784134d nvidia-drm-outputclass.conf
c5aa7b8abe69e72bfdc6b9ee8afbfd350bcc557e894558f2e6e4087fa9aa0dd8 systemd-homed-override.conf
1d053c5078387021338cfc3a732bed61be1a20a549775573788e9134775c8149 systemd-suspend-override.conf
```

AUR nvidia-390xx-settings @ 6104269b087751509b904d9282be28440e514c9e 

https://aur.archlinux.org/cgit/aur.git/snapshot/nvidia-390xx-settings.tar.gz?id=6104269b087751509b904d9282be28440e514c9e

626b0e02a0a479dc63bf6440de7e4608d7d30f98daebed1000654e845443b75d

```text
a572df14980780cb6abcf5286f4f450a52aea99ae983df412fa3127bfdfef7c9 .SRCINFO
6d0c2fa2b6642ac7289b3d68ec48726271e28db6752c5a8d42d05764f43daec7 0001-nvidia-settings-Make-VDPAUDeviceFunctions-static-to-.patch
6543138a90c7a3a136d7bb413d72b3276d3e1f5ae6430cfe28a509cf1c56071a PKGBUILD
9af80b63e29f7da96787182809ec9c9ba32d2fedbfe91628271fdf2a67076840 libxnvctrl_so.patch
```

Utils 390.157-24 (vnctdj and contributors) splits utilities, DKMS and
OpenCL. The NVIDIA driver is proprietary (custom), not GPL. The AUR rules
request mode 0666 for NVIDIA nodes. Do not enable these rules automatically.
The 20 kernel and GCC compatibility patches apply in recipe order. The 6.18
workqueue patch changes flushing to a no-op on 6.18 and later. Test shutdown
and suspend on hardware before considering deployment.

Settings 390.157-1 (Jonathon Fernyhough and contributors) declares GPL2.
NVIDIA settings COPYING is GPL v2. Preserve file-specific licenses including
libXNVCtrl. Apply shared-library and static VDPAU fixes first. Arch has GTK3,
no GTK2 in the checked repos. The local recipe diff removes GTK2 targets and
the build-only driver requirement. The runtime dependency remains.
No AUR package is installed. Source payload hashes follow.

```text
5bebbca6e8fed5d6b9d81070fb9e351f18edc534952553cbdc71e8fd0b9b328a driver.run
208503533bd0c29fb1a4d958ba4af3610df6882a503000e08aca22b7d91c5a84 settings.tar.gz
8177f97513213526df2cf6184d8ff986c675afb514d4e68a404010521b880643 nvidia-settings-390.157/COPYING
2d9cee4b28441c3a660d8f01db8f2461be9a130e7ec610a4b05527498db08274 nvidia-settings-390.157/src/Makefile
```

driver.run denotes NVIDIA-Linux-x86_64-390.157.run. settings.tar.gz is the
NVIDIA/nvidia-settings 390.157 archive. Verify BLAKE2b and SHA512 respectively
against the pinned .SRCINFO files.

UNVERIFIED: individual AUR patch grants and redistribution rights, GTK3 build,
DKMS compilation against linux-lts, module loading, GT 610 operation and
shutdown. Private CI only. Do not redistribute artifacts without review.

## M8 Arch and capture evidence

Official core, extra and multilib x86_64 file databases from
https://geo.mirror.pkgbuild.com/ . Extra scx-scheds 1.1.5-1 provides
scx_bpfland, scx_cake and scx_lavd. CI checks availability without enabling it.
Breeze Icons 6.33.0-1 and Papirus 20260801-1 share preferences-system
and system-software-install.

```text
d00c620fda81811b2bb63172e9206204f9b037caa04ab06ae41c820946dec0df db/breeze-icons.files
d04e2e61281f8654779471a5dd0c668e516b9a4eca84232b0c482ec9a3d42fb0 db/papirus-icon-theme.files
2329e9b3b6fbe14725a44db18a5c371ff2b6975c09bcdf8589e84d54d5bc3cef db/linux-lts-headers.files
c6bbe6572a0582dce8243b05ba7eaadfdaab3b502292d072a5ca9e1a7949fa3e db/scx-scheds.files
```

flightlessmango/MangoHud @ 9fd75c98d26cbfe424fd81dd5560357076cfc2c4.
Use autostart_log and log_duration in seconds. log_interval=0 requests
per-frame output. Ignore separate summary CSVs. Read sched_ext root/ops
per https://docs.kernel.org/scheduler/sched-ext.html and sched_bore
when the BORE sysctl exists. Missing values do not prove EEVDF.

```text
9260c87676bde83015418290162125e1d1a7bc83400d9c5762fcabc7fcb6d48e README.md
182e16256cde8d3891c749bf8407a7334a5fa3a62e11b9cde4143228121f280c src/logging.cpp
770c4e50d2b3d01f70998b399e3046f4b1f986b0b8a0a3e8ee5fdea72d0bc55c src/overlay.cpp
```

UNVERIFIED: real SDDM cache and taskbar rendering, GitHub package jobs,
repo installation, real MangoHud 0.8.4 captures and performance gains.
