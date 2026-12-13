# Upstream

This folder started as an exact copy of Onefinity's firmware source:

- Repository: https://github.com/OneFinityCNC/onefinity-firmware
- Commit: `f68f2e5c885003570ae8c09cc4aa274a8354c11a` (2025-09-07, "making component reactive")

That commit is the one that matches the official `onefinity-1.6.6.tar.bz2` release. Building its web
interface reproduces the released `index.html` byte for byte, and its Python and scripts are identical to the
release. The repository's later commits (labeled 1.6.7, Easy Adapter work) were never released and are not
included.

The firmware is licensed under the GPL (see `LICENSE`).
