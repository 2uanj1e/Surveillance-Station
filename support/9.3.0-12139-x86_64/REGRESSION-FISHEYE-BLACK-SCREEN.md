> Historical analysis retained for traceability. Current candidate, hashes and installation count are defined by `REGRESSION-AVC-INTEGRITY.md`, `patch-manifest.json` and `VERIFICATION.md`. In particular, the e198018 AVC1 OR restoration is superseded; current standard payload has 11 files.

# 9.3.0-12139 x86_64 delayed fisheye preview/playback black screen

## Runtime evidence

Commit `9cb56e2e364a4000731a9f5e7e40c89aafd1557a` initially allowed live preview and
recording playback. By the next day, two ordinary cameras still worked while two
Hikvision fisheye cameras had black live preview and black in-app playback. Recording
files continued to be created.

The captured failure-period file was inspected independently:

```text
file             Living room-20260830-102738.mp4
SHA-256          0d77ef637ad2e745dc3f3f477b6b73af572b58ec1793ee69961902249bc3cafe
video            H.264 High@5.1, 4000x3000, about 19.96 fps
decoded          499/499 frames
IDR              24, approximately one per second
black/corruption none detected
```

Software decoding, VideoToolbox, the Surveillance Station Client decoder test, a
browser video element, WebGL texture upload, and the 12139 `FisheyeDewarp.js` renderer
all produced valid pictures. This excludes a damaged recording, missing camera frames,
and a general WebGL/texture-size failure.

## Initialization mismatch

The MP4 sample entry says `avc1`, but its `avcC` is only seven bytes:

```text
01 4d 40 1e ff e0 00
```

That placeholder describes Main@3.0 and contains zero SPS and zero PPS entries. The
actual in-band SPS starts with `67 64 00 33` (High@5.1), and SPS/PPS are carried in the
IDR samples. Whole-file players can scan those samples and recover; Surveillance
Station live/playback streaming may instead rely on its initialization description.

## Candidate interaction under test

12139 adds this chain immediately before `MP4Stream::InputData`:

```text
0x4CFF28  MediaBlock::IsAVC1()
0x4CFF2D  or al,[rsp+0x23]
0x4CFF37  MediaBlock::SetAVC1(bool)
0x4CFF46  MP4Stream::InputData(MediaUnit*)
```

The earlier candidate replaced file offset `0xCFF2D` with four NOPs. Restoring the OR
can change behavior only when `IsAVC1()==false && shared_override==true`; ordinary
streams whose result is already true are unchanged. The delayed, fisheye-only symptom
and empty `avcC` are consistent with this condition, but no runtime trace has yet proved
both inputs. The change below is therefore a diagnostic A/B candidate.

## Minimal A/B correction

Restore only the official AVC1 merge:

```text
sbin/sscamerad file 0xCFF2D
90 90 90 90
->
0A 44 24 23
```

Retain:

```text
sscamerad    0xB58A9 = EB 45
sswebstreamd 0x2F363 = E9 5D 04 00 00 90
sscamerad    1200-second safety comparison unchanged
```

Candidate `sscamerad` SHA-256:

```text
055e2796f1958b6729ed61c29a547dfd599d35e508b7e6c2c86bd0cee740e7bf
```

## Regression risk

When `shared_override` is true, restoring the OR can force a stream whose real
`IsAVC1()` result is false into the AVC1 path. The candidate could therefore affect an
Annex-B/non-AVC1 stream or reintroduce an earlier shared-state failure. Keeping
`0xB58A9` does not remove this separate risk. The supplied fixture is H.264 only, so
the result must not be generalized to H.265 before a separate test.

## Acceptance gate

1. Install the corrected payload and restart Surveillance Station.
2. Verify live preview for both fisheye and both ordinary cameras, and verify new
   recordings in Surveillance Station playback. Replaying the old MP4 is informational:
   changing `sscamerad` cannot rewrite its existing metadata.
3. Record a new fisheye clip and inspect `avcC`; prefer `extradata_size > 7` with non-zero
   SPS/PPS entries. If the file keeps in-band SPS/PPS, capture the actual `sswebstreamd`
   initialization segment before drawing a stronger container conclusion.
4. Run continuously past the prior next-day failure point and past 3,000 seconds with at
   least two recording rotations.
5. Confirm new preview sessions and new-recording playback remain visible, MP4 creation
   continues, and `Exceed header reserved time but no I frame` does not recur.

Static verification proves the intended bytes and rollback behavior. Only this live A/B
gate establishes that the delayed fisheye regression is closed.
