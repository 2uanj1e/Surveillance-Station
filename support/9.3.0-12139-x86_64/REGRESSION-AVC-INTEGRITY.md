# Local candidate: AVC format-state integrity, 12139 standard x86_64

## Status

Prepared from `e198018c1f04b1af8d60192c76d96fef42b0793b` on 2026-09-07.
Local static and isolated-instruction regression only. No new NAS deployment or
multiday success is claimed; the original on-NAS failure-state fields have not
been captured. This document supersedes the earlier OR-restoration experiment.

## Evidence behind this candidate

- Three failing exports contained zero decodable video frames across H.264/HEVC.
- One file's physical mdat starts with exactly the total audio byte count, followed
  by zeros equal to its total indexed video byte count. Another video-only file
  has sample offsets far beyond an 8 MiB physical file.
- Forty successive malformed sample lengths matched the NAS demux log.
- A later post-restart HEVC export decoded 2792 frames, but the source was still
  growing; this is short-term recovery, not closed-file or multiday validation.
- Exact official binaries show `SetAVC1` writes only a flag. Normal conversion also
  creates an AvcList, but a pre-existing true flag bypasses that conversion.
- `MuxSingleBlock` iterates the AvcList when flagged. An empty list previously
  wrote zero bytes yet still reached `UpdateHeaderInfo`, which advances sample
  and logical-byte counters. Physical allocation uses 8 MiB blocks separately.

The observed file shape is a strong match, but not a live trace of those fields.

## Two narrowly scoped corrections

### 1. Prevent the inconsistent state being manufactured upstream

`sscamerad` file offset `0xCFF2D`:

```text
e198018: 0A 44 24 23
candidate: 90 90 90 90
```

Keep the genuine `IsAVC1()` result instead of OR-ing in an unrelated shared/time
state. This prevents that code block from setting a true flag without constructing
the list. Existing true flags with valid lists are preserved. The original
1200-second timeout and existing `0xB58A9` path remain unchanged.

This camera binary is byte-identical to 9cb56e2, which had a separately reported
fisheye failure. Therefore this change alone must not be presented as a complete
fix; the second guard and new regression coverage are the additional work here.

### 2. Do not invent an index for an empty flagged block

`libsslive555.so` file offset `0x30810`:

```text
official:  0F 84 CD FE FF FF  ; je 0x306E3, index update
candidate: 0F 84 DD FE FF FF  ; je 0x306F3, common completion
```

Only the displacement byte at `0x30812` changes. The new target skips the single
`UpdateHeaderInfo` block, while retaining the optional timestamp update, restoration
of the original Length, both owned reference releases, stack canary and return.

**Semantics: consume/drop the malformed unit without adding a sample; return 0
remains the caller's processing-progress value.** It is not a new error code, a
successful video write, or automatic recovery of the missing video frame.

All three located local callers dequeue the unit before calling; they do not
re-enqueue it, so this does not create an infinite retry on one bad unit. Do not
jump to `0x308D8`/`0x3094A`: those null-result paths do not release a non-null
processed unit. Do not skip to `0x306FE`: it bypasses timestamp progress used by
subsequent audio scheduling.

Normal nonempty-list and raw/audio branches retain the original instruction path.
The guard does not validate malformed **nonempty** lists or handle actual disk
write failure; those are separate remaining work, not claimed fixed here.

## File identities

| File | Candidate SHA-256 |
|---|---|
| `sbin/sscamerad` | `616d97a0e86f120fb0b80ec176fca9384f02cb7d3d596a13e760a9b7a1009861` |
| `lib/libsslive555.so` | `272e4beff7c436dd2d805128184b9264c55573a3e4d232543d3377aeba3b5a9a` |
| unchanged `sbin/sswebstreamd` | `73cbaa2b03028e3153c5fb9e05b57fd85f38fbafcfb36da562ef9d750549a7b0` |

The mux official baseline is `b1ffc9c169f58def1d293241e8d5ba84773f0cd74f9fb78de437a14608e0143a`.
The immutable `libssmodule_base.so` regression fixture is
`2b08f8ef82d6d36ec458bbbeffa9ca37c8ae771da01956dd655d2b50cf935129`;
it is never installed by the patch manifest.

## Regression method and boundaries

`tools/verify_avc_integrity.py` uses actual candidate files, exact hash-pinned
baseline files, pyelftools and Unicorn. It executes real code for the two separated
recorder state blocks, CheckToConvertAVC1/ConvertAVC1, MediaBlock accessors/list move
and the full MuxSingleBlock function through cleanup/return.

Synthetic H.264/HEVC NAL fragments exercise *framing and state*, not image-decoder
validity. C++ allocation/list insertion, I/O, the index-update body, and deleting
destructors are hooked. Recorder blocks are bridged by manually setting the next
block's registers. No claim is made that a full Linux process, kernel I/O, finished
MP4 file or real camera session is running under the test.

90 cases cover:

- 64 baseline/candidate instruction-chain cases: H.264/HEVC, 86400/93600/93601/259200
  synthetic seconds, shared state 0/1, true-valid-list and false-unconverted input.
- 16 empty-list/valid-list cases: same/distinct processed object, timestamp-update
  choices, reference cleanup and return values.
- 2 raw/nonvideo controls.
- 8 zero-byte/only-start-code edge cases.

Baseline has 12 synthetic state cases with zero bytes but an index-update call;
all 32 candidate normal-input state cases write the expected bytes. The final
empty-list guard produces zero writes and zero index-update calls, with balanced
references. This is a local behavior check, not production stability certification.

## Deferred, rather than silently "fixed"

- Range/Content-Length underflow, malformed nonempty-list bounds, positive short
  read handling, and arbitrary DoMuxWrite errors are not modified here.
- Previously corrupted files are not rewritten or recovered.
- On-NAS library hashes, exact failure-state inputs, closed fish-eye recordings and
  a multiday run covering the prior failure window remain acceptance requirements.

## Deployment/rollback boundary

No deployment is performed while preparing this local candidate. Standard 12139
x86_64 now requires the complete 11-file payload. Source file presence is checked
before package stop; detailed hash verification is in the local verifier. Keep
an independent baseline, validate installed hashes and original backups before any
NAS experiment, and account for the short recording gap during package stop/start.

A repository payload rollback is not NAS uninstallation. Actual NAS recovery uses
this candidate's `activated.sh -r` with all 11 entries after checking backup hashes;
an older script omits `libsslive555.so`. Applying an older 10-file candidate over
this one alone also leaves the new library in place. There is no promise that an
inherited `_backup` file matches the current DSM/package version.
