> Historical analysis retained for traceability. Current candidate, hashes and installation count are defined by `REGRESSION-AVC-INTEGRITY.md`, `patch-manifest.json` and `VERIFICATION.md`. In particular, the e198018 AVC1 OR restoration is superseded; current standard payload has 11 files.

# 9.3.0-12139 x86_64 long-running preview/playback black-screen regression

## Runtime evidence

After deploying commit `1b825f65842619cebff9ea9c85749fef29a70dcc` and running for an extended period:

- live preview became black;
- recording playback also became black;
- the recording timeline/status continued to report that recording was active.

Preview and playback share the `sswebstreamd` `MixStreamer` output path, so this is highly consistent with a Web mux fault. This original `1b825f6` event did not include an independently preserved MP4. A later, separate `9cb56e2` fisheye-only event did provide a file that decoded 499/499 frames; see `REGRESSION-FISHEYE-BLACK-SCREEN.md` for its empty `avcC` finding and the diagnostic `sscamerad@0xCFF2D` A/B candidate.

## 9.3 shared preview/playback gate

The official 12139 `sbin/sswebstreamd` contains a 9.3-added gate in the `MixStreamer` constructor:

```text
official size   470347
official SHA256 fc2f6363c6399e29e09818f6d01fb7b27bc9f4463a5097eef642c35d31a3ba3a
```

Control flow:

```asm
0x42F357  lock cmpxchg [shared+8],rsi
0x42F35C  mov eax,[shared+0x2c]
0x42F361  test eax,eax
0x42F363  je 0x42F920

0x42F369  mov byte [this+0x4F0],0    ; force blMux=false

0x42F920  mov rax,[shared+8]
0x42F925..0x42F932  abs(time_delta)
0x42F935  cmp rdx,0x16DA0            ; 93,600 seconds / 26 hours
0x42F93C  jle 0x42F7C5               ; parse requested blMux value
0x42F942  jmp 0x42F369               ; force false
```

The time base belongs to the shared object and is not necessarily the current `sswebstreamd` PID start time. A non-zero shared status can take the same forced-false path earlier.

At `0x42F7C5`, the code reads the `blMux` request field and writes `[this+0x4F0]` to `1` when it equals `true`, otherwise to `0`. The candidate therefore does not force muxing on when the client omitted or disabled it.

## Why both preview and playback fail

The same `MixStreamer` instance selects its reader from `stmSrc` after the common gate:

| `stmSrc` | Reader |
|---:|---|
| `0` | `LiveStreamReader` |
| `1` | `RecStreamReader` |

When `[this+0x4F0]` is zero, consumers at `0x4250D6`, `0x4285A2`, and `0x42883C` return early and skip the two mux object initialization paths. These branches have no direct error log, which is consistent with black output while the daemon and recorder remain active.

The 9.2.3 implementation directly parsed `blMux` and did not contain a `93600` constant.

## Candidate patch

```text
sbin/sswebstreamd
file 0x2F363 / VA 0x42F363

0F 84 B7 05 00 00
->
E9 5D 04 00 00 90
```

Result:

```asm
0x42F363  jmp 0x42F7C5
0x42F368  nop
```

The jump target is the existing normal `blMux` parser. The preceding cache lookup, time compare-and-swap, and status read remain intact. After parsing, the existing branches at `0x42F880/0x42F886` return to `0x42F370`, so the remaining constructor parsing and initialization still execute; the candidate removes the shared-state/age force-false effect rather than skipping the rest of the constructor.

```text
candidate SHA256 73cbaa2b03028e3153c5fb9e05b57fd85f38fbafcfb36da562ef9d750549a7b0
changed_bytes    5
```

The fixed-width instruction replacement is six bytes; five byte positions actually differ because one original/replacement byte is already `00`.

## Version-specific installation

`sswebstreamd` is appended to `PATCH_FILES` only for:

```text
VERSION=9.3.0-12139
ARCH=x86_64
SUFFIX=<empty standard package>
```

DVA variants, ARM packages, and other Surveillance Station versions keep the historical global file list. A required-file preflight runs before the package is stopped so an old/incomplete offline payload or tolerated HTTP 404 cannot silently omit `sswebstreamd`.

## Acceptance test

### Immediate diagnostic

1. Preserve the official/old installed hash, current logs, and a black-screen screenshot.
2. Preserve one recording created during the black-screen period.
3. Install the candidate and confirm the installed `sswebstreamd` SHA-256 is:

   ```text
   73cbaa2b03028e3153c5fb9e05b57fd85f38fbafcfb36da562ef9d750549a7b0
   ```

4. Open a new live-preview session.
5. Replay the recording preserved from before the patch.
6. Replay a new recording created after the patch.

If the old recording becomes visible after changing only `sswebstreamd`, the stored recording was valid and the failure was in the common Web reader/mux output layer.

When possible, copy the old recording to a computer and independently confirm that it contains decodable video:

```bash
ffprobe -v error -select_streams v:0 -count_frames \
  -show_entries stream=codec_name,width,height,nb_read_frames \
  -of default=noprint_wrappers=1 RECORDING.mp4
```

### Long-run gate test

1. Keep the same camera, codec, recording plan, and client path.
2. At `t0`, open a new `blMux=true` MixStreamer session and record the exact time so the shared time base is initialized/observed.
3. Keep Surveillance Station, `sswebstreamd`, and the shared object state running without restart/reset for at least 27 hours; 30 hours is preferred.
4. After crossing 93,600 seconds from `t0`, create brand-new preview and playback sessions.
5. Confirm live preview and both old/new recording playback remain visible.
6. Confirm recording files and segment rotation continue normally.
7. Confirm no new `sswebstreamd` crash or resource-growth regression.

## Rollback

Byte-level rollback:

```text
0x2F363:
E9 5D 04 00 00 90
->
0F 84 B7 05 00 00
```

Official file hash:

```text
fc2f6363c6399e29e09818f6d01fb7b27bc9f4463a5097eef642c35d31a3ba3a
```

On a NAS, use the same version of the script that installed this ten-file payload:

```bash
./activated.sh -r
```

An older nine-file `activated.sh` does not know about `sswebstreamd` and will not restore its `_backup` file.
