# 9.3.0-12139 standard x86_64: local AVC-state integrity candidate

**Status: local candidate; not deployed, not proven stable on a NAS.**

This branch addresses the reproduced empty-AVC-list / phantom-index path.
It does not claim to repair existing corrupt recordings or every earlier fisheye
playback problem. The former `e198018` OR-restoration experiment is superseded.

## Exactly what changes from e198018

| File | Change | Purpose |
|---|---|---|
| `sbin/sscamerad` | `0xCFF2D: 0A442423 -> 90909090` | Do not set AVC1 true solely from shared/time state without constructing its NAL list. |
| `lib/libsslive555.so` | `0x30810: 0F84CDFEFFFF -> 0F84DDFEFFFF` | An empty flagged list joins normal cleanup at `0x306F3`, skipping only the sample-index update. |

The mux guard **consumes/drops the malformed block**, returns the existing zero
processing status, and retains both references' cleanup and timestamp progress.
It is not recovery of that frame. It closes the empty-list case, **not arbitrary
write failures, short writes, invalid nonempty lists, or storage faults**.

The earlier `sscamerad@0xB58A9` jump, `sswebstreamd@0x2F363` change, and original
1200-second timeout bytes are unchanged. The camera binary is again identical to
9cb56e2; the *new* mux guard makes this candidate different from that old build.
That old build had a reported fisheye issue, so live validation remains essential.

## Version-specific payload

There are **11 installed files** for exactly `9.3.0-12139:x86_64:<standard>`:
the historical 9-file list plus `sbin/sswebstreamd` and `lib/libsslive555.so`.
DVA, ARM and other versions keep their historical list and have not gained support
from this candidate. Missing either extra fails the file-presence preflight before
the package stop boundary.

`official/.../lib/libssmodule_base.so` is an immutable test fixture for actual
MediaBlock instructions; it is deliberately absent from the installation manifest.

## Verification

Static hash/manifest, branch targets, fixture identity and installer selectors:

```sh
bash support/9.3.0-12139-x86_64/verify.sh
```

Isolated x86-64 instruction regression (run on the development computer; do not
install Python tools on the NAS for deployment):

```sh
python3 -m venv /tmp/ss-avc-regression-venv
/tmp/ss-avc-regression-venv/bin/python -m pip install   -r support/9.3.0-12139-x86_64/requirements-regression.txt
/tmp/ss-avc-regression-venv/bin/python tools/verify_avc_integrity.py   --repo-root "$PWD" --output /tmp/ss-avc-regression.json
```

This test executes the real time/flag blocks, AVC converter, getters/list move and
MuxSingleBlock prologue through cleanup/return. It uses synthetic NAL fragments and
explicit hooks for C++ allocation services, I/O, index-update entry and destructors.
It is **not a complete DSM process, a generated MP4 file, or a multiday recording test**.

Machine result: `AVC_INTEGRITY_TEST_RESULTS.json`.
Exact commands, literal outputs and rollback checks: `VERIFICATION.md`.
Design, evidence and acceptance limits: `REGRESSION-AVC-INTEGRITY.md`.

## Local handoff and rollback

Keep the e198018 baseline and the new candidate in separate directories. Use the
whole candidate directory for an offline test, never mix only selected files into
an older folder. No online install is recommended while this branch is local.

Repository payload rollback/reapply (only moves the local payload directory):

```sh
bash support/9.3.0-12139-x86_64/rollback.sh
bash support/9.3.0-12139-x86_64/reapply.sh
```

For an actual NAS install, rollback is the same candidate's **11-file**
`activated.sh -r`; verify the original backup identities first. An older 10-file or
9-file script does not restore the newly added library. Merely applying e198018 over
this candidate is also incomplete because e198018 has no library entry.

The inherited installer still does not implement a fully atomic installation or
validate the version of pre-existing `_backup` files. The local test fixtures do
not prove an arbitrary existing NAS backup history is correct. Do not treat an
installer completion message as the long-run acceptance result.

## Live gate still open

Verify installed hashes, live preview and completed new recordings from both
ordinary/H.265 and fisheye/H.264 cameras, then file rotation beyond 3000 seconds
and multiple days covering the previous failure window. Event-only cameras should
be evaluated when events actually trigger, not by absence of a new file alone.
Existing all-zero/missing media is not restored by this patch.
