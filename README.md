# Updated TWRP for the Galaxy Note 3 (Snapdragon models)

This is [TeamWin's TWRP 3.7.0_9](https://twrp.me/samsung/samsunggalaxynote3qualcomm.html) with two parts replaced, made
for my [LineageOS 23.2](https://github.com/SpinStudios77/android_device_samsung_hlte/releases). The interface and the
functions are the same, and it still calls itself 3.7.0_9.

## Which file

| File | Models |
|---|---|
| `twrp-3.7.0_9-hlte-lolz-20261231` | SM-N9005, SM-N900P |
| `twrp-3.7.0_9-hltekor-lolz-20261231` | SM-N900K, SM-N900L, SM-N900S |
| `twrp-3.7.0_9-hltetmo-lolz-20261231` | SM-N900T, SM-N900W8, SM-N900R4 |
| `twrp-3.7.0_9-hltechn-lolz-20261231` | SM-N9008V |

Each has the kernel and the hardware description of the ROM for the same models. Only the first one has been tried on a real
phone (SM-N9005). If yours doesn't start, flash TeamWin's image for your model again with Odin, and please report back.

## Why

The kernel in the official image has an old driver for f2fs, the file system of the internal storage. Right after
installing the ROM, it couldn't read some freshly written files ("I/O error" in red), and Android had to repair the
storage at the next start.

## What is different

| Part | Now | Source code |
|---|---|---|
| Kernel and device trees | the ROM's own | [android_kernel_samsung_msm8974](https://github.com/SpinStudios77/android_kernel_samsung_msm8974), branch `lineage-23.2-lolz`, commit `5d3959cf` |
| `/sbin/fsck.f2fs` | version 1.16 | [f2fs-tools of Android](https://android.googlesource.com/platform/external/f2fs-tools), commit `e5aaa29`, build target `fsck.f2fs_ramdisk` |
| Start options | `ehci-hcd.park=3` and `androidboot.selinux=permissive` added | `repack.py` |
| Everything else | unchanged | [TeamWin](https://github.com/TeamWin) |

The new kernel also fixes that the screen came back on by itself a few seconds after it was switched off.

`mkfs.f2fs` stays the old one on purpose: a newer one could switch on features that the phone's kernel doesn't know.

## Installing

* **In TWRP:** Install > Install Image, choose the `.img` file, then Recovery.
* **With Odin:** put the `.img.tar.md5` file into AP. This package hasn't been tried with Odin yet, please report back.

## Building it yourself

```
m fsck.f2fs_ramdisk          # in the source code of LineageOS 23.2, then strip the file
./repack.py twrp-3.7.0_9-0-hlte.img boot.img fsck.f2fs twrp-new.img   # boot.img: from the ROM for your model
```

## License

TWRP is licensed under the GPL-3.0, the kernel and f2fs-tools under the GPL-2.0. The script here is GPL-3.0 as well.
