# Surveillance Station 9.3.0-12139 x86_64 support

## Scope

- Upstream baseline: `b168413c9793f97883739d1c4031f596b0ccac18`
- Package: `SurveillanceStation-x86_64-9.3.0-12139`
- Variant: standard x86_64 NAS package; DVA and ARM payloads are not included.
- Runtime payload: `patch/9.3.0-12139/SurveillanceStation-x86_64-9.3.0-12139`

`activated.sh` resolves the package version and architecture into that exact directory. For the standard `9.3.0-12139` x86_64 package only, it appends the version-specific `sbin/sswebstreamd` candidate and requires the complete ten-file payload before stopping Surveillance Station.

## Reproducible build

The original files remain under `official/9.3.0-12139/...`. The modified files are always regenerated from those originals with guarded, fixed-width edits:

```bash
python3 tools/build_binary_patch.py \
  --manifest support/9.3.0-12139-x86_64/patch-manifest.json
```

Every patch record asserts the original bytes before writing. A wrong build, offset, overlapping edit, size change, unexpected extra byte change, or checksum mismatch makes the command exit non-zero.

## Verification

```bash
support/9.3.0-12139-x86_64/verify.sh
```

This checks:

1. `activated.sh` shell syntax;
2. the global nine-file list plus the version-specific `sswebstreamd` file expected only by standard 12139 x86_64, including an exact-official guard for `sscmshostd`;
3. baseline and modified SHA-256 values;
4. exact manifest-only byte differences;
5. unchanged file sizes and x86_64 ELF headers;
6. the baseline, modified, and human-readable diff support artifacts.

The compatibility work is statically verified. A real DSM run is still required to confirm package start, camera availability, recording, playback, and the license display on the target NAS. In particular, the `sscamerad` candidate must run beyond 3000 seconds and complete at least two MP4 rotations, while the `sswebstreamd` candidate must keep new preview/playback sessions visible beyond its old 93,600-second boundary.

## Patch design notes

- Seven files contain fixed-width changes: `libssutils.so`, `sscamerad`, `sscored`, `ssdaemonmonitord`, `ssroutined`, `ssmessaged`, and the version-specific `sswebstreamd`.
- The earlier `sscmshostd` entry-point changes were removed after the full-package audit showed that 9.3 had already deleted the old MonoTime preconditions, leaving only the legitimate `SlaveDataCache::SyncToFile` work. The payload now keeps this file byte-identical to the official 12139 binary.
- Follow-up testing reproduced a recording failure at approximately 3000 seconds while RTSP and real IDR frames continued. The timing matches an approximately 1800-second segment boundary plus the 1200-second `StmMuxerExec::ChkExceedTimeClosing` grace period.
- The `sscamerad` candidate keeps the 1200-second safety timeout intact and retains only the normal-path jump at file offset `0xB58A9`. The delayed, fisheye-only failure and empty `avcC` sample make the earlier `0xCFF2D` removal the narrowest remaining A/B variable, so the official `SetAVC1(IsAVC1() | shared_override)` bytes are restored for diagnostic testing. The runtime condition values have not yet been traced.
- Long-running testing of commit `1b825f6` produced black live preview and black recording playback while the UI still reported recording active. The common upstream `sswebstreamd` `MixStreamer` gate forced `blMux=false` before selecting `LiveStreamReader` or `RecStreamReader`; the new candidate jumps to the existing normal request parser at file offset `0x2F363`. Stored MP4 validity remains an explicit runtime check.
- `libssffmpegutils.so` and `ssexechelperd` remain unchanged because their direct 9.2.5 gate successors already follow the normal path.
- `BINARY_DIFF.tsv` is the human-readable offset table; `patch-manifest.json` is the machine-verifiable source of truth.
- See `REGRESSION-3000S.md` for evidence, decision boundaries, and the live acceptance test.
- See `REGRESSION-BLACK-SCREEN.md` for the shared preview/playback gate, exact candidate, 27–30 hour acceptance test, and rollback boundary.
- See `REGRESSION-FISHEYE-BLACK-SCREEN.md` for the playable fisheye recording evidence, malformed `avcC` diagnosis, the `0xCFF2D` correction, and the four-camera acceptance gate.
- See `AUDIT-ALL-ELF.md` for the 12,489-file/207-ELF audit, historical branch mappings, and the reasons other candidates were not added.

## Rollback

Repository payload rollback (moves the payload into a recoverable archive):

```bash
support/9.3.0-12139-x86_64/rollback.sh
```

Reapply the archived payload:

```bash
support/9.3.0-12139-x86_64/reapply.sh
```

On a NAS where `activated.sh` has already replaced package files, use its existing restore path:

```bash
./activated.sh -r
```

Use the same ten-file version of `activated.sh` for rollback. An older nine-file script will not include `sswebstreamd` in its uninstall loop.

For an offline test, use this checkout directly. For an online test, set the script's existing `REPO` and `BRANCH` environment variables to the exact pushed fork branch; the default upstream branch does not receive this candidate automatically.
