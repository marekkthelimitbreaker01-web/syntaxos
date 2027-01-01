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
