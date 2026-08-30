# Verification record — 9.3.0-12139 x86_64

- Date: 2026-08-30 (Asia/Shanghai)
- Local branch: `codex/fix-12139-fisheye-avc1-init`
- Upstream merged input: `29490de0b383d91936c712d58cc15e7e510a7529`
- Runtime-tested input: `1b825f65842619cebff9ea9c85749fef29a70dcc`
- Fisheye runtime-tested input: `9cb56e2e364a4000731a9f5e7e40c89aafd1557a`
- Official input: `official/9.3.0-12139/SurveillanceStation-x86_64-9.3.0-12139`
- Corrected output: `patch/9.3.0-12139/SurveillanceStation-x86_64-9.3.0-12139`
- Full audit: `support/9.3.0-12139-x86_64/AUDIT-ALL-ELF.md`
- Black-screen analysis: `support/9.3.0-12139-x86_64/REGRESSION-BLACK-SCREEN.md`
- Fisheye analysis: `support/9.3.0-12139-x86_64/REGRESSION-FISHEYE-BLACK-SCREEN.md`

## 1. Baseline and corrected `sscmshostd` behavior

Command:

```bash
git show \
  29490de0b383d91936c712d58cc15e7e510a7529:\
patch/9.3.0-12139/SurveillanceStation-x86_64-9.3.0-12139/sbin/sscmshostd \
  > /tmp/sscmshostd-12139-merged.bin

python3 - <<'PY'
from pathlib import Path
import hashlib
before = Path('/tmp/sscmshostd-12139-merged.bin').read_bytes()
after = Path('patch/9.3.0-12139/SurveillanceStation-x86_64-9.3.0-12139/sbin/sscmshostd').read_bytes()
print('BASELINE_SHA256=' + hashlib.sha256(before).hexdigest())
print('MODIFIED_SHA256=' + hashlib.sha256(after).hexdigest())
print('SIZE_BEFORE=%d SIZE_AFTER=%d' % (len(before), len(after)))
for off, size in [(0x225E0, 3), (0x23540, 3)]:
    print(f'{off:#x}: {before[off:off+size].hex()} -> {after[off:off+size].hex()}')
print('DIFF_BYTES=' + str(sum(a != b for a, b in zip(before, after))))
PY
printf 'EXIT_STATUS=%d\n' "$?"
```

Literal output:

```text
BASELINE_SHA256=5bf9d50ce939e75446e6b652d9c6b42c97e65d03f9ab5cfc57261a0c1686d5d8
MODIFIED_SHA256=7654d6660c0d5bfd74d13e38de76cb67d1a10c4e05090164344adb68f26da0e9
SIZE_BEFORE=409715 SIZE_AFTER=409715
0x225e0: 31c0c3 -> 534889
0x23540: 31c0c3 -> 415455
DIFF_BYTES=6
EXIT_STATUS=0
```

The merged input returned immediately at both function entries:

```text
4225e0: 31 c0    xor eax,eax
4225e2: c3       ret
423540: 31 c0    xor eax,eax
423542: c3       ret
```

The corrected output restores the official function prologues and reaches the existing three `SlaveDataCache::SyncToFile` calls:

```text
4225e0: 53          push rbx
4225e1: 48 89 fb    mov rbx,rdi
4225e4: e8 ...      call 0x4188d0
4225e9: 48 8d ...   lea rdi,[rbx+0x258]
4225f0: e8 ...      call 0x414a00

423540: 41 54       push r12
423542: 55          push rbp
423543: bd ...      mov ebp,0xffffffff
42354c: 48 81 ...   add rdi,0x258
423553: e8 ...      call 0x414a00
```

## 2. Baseline and modified `sswebstreamd` behavior

Command:

```bash
python3 - <<'PY'
from pathlib import Path
import hashlib
base = Path('official/9.3.0-12139/SurveillanceStation-x86_64-9.3.0-12139/sbin/sswebstreamd').read_bytes()
mod = Path('patch/9.3.0-12139/SurveillanceStation-x86_64-9.3.0-12139/sbin/sswebstreamd').read_bytes()
off = 0x2F363
print('BASELINE_SHA256=' + hashlib.sha256(base).hexdigest())
print('MODIFIED_SHA256=' + hashlib.sha256(mod).hexdigest())
print(f'SIZE_BEFORE={len(base)} SIZE_AFTER={len(mod)}')
print(f'{off:#x}: {base[off:off+6].hex()} -> {mod[off:off+6].hex()}')
print('DIFF_BYTES=' + str(sum(a != b for a, b in zip(base, mod))))
rel = int.from_bytes(mod[off+1:off+5], 'little', signed=True)
print('JUMP_TARGET=' + hex(off + 5 + rel))
print('TIME_COMPARE=' + mod[0x2F935:0x2F93C].hex())
PY
printf 'EXIT_STATUS=%d\n' "$?"
```

Literal output:

```text
BASELINE_SHA256=fc2f6363c6399e29e09818f6d01fb7b27bc9f4463a5097eef642c35d31a3ba3a
MODIFIED_SHA256=73cbaa2b03028e3153c5fb9e05b57fd85f38fbafcfb36da562ef9d750549a7b0
SIZE_BEFORE=470347 SIZE_AFTER=470347
0x2f363: 0f84b7050000 -> e95d04000090
DIFF_BYTES=5
JUMP_TARGET=0x2f7c5
TIME_COMPARE=4881faa06d0100
EXIT_STATUS=0
```

The official branch can force `[MixStreamer+0x4F0]=0` when the shared state is non-zero or its age exceeds 93,600 seconds. The modified branch jumps to the existing request parser at `0x2F7C5`; it does not force `blMux=true`. The original comparison bytes remain for exact auditing, but the new jump bypasses the age branch's prior entry path.

## 3. Baseline and modified `sscamerad` behavior

Command:

```bash
python3 - <<'PY'
from pathlib import Path
import hashlib
base = Path('official/9.3.0-12139/SurveillanceStation-x86_64-9.3.0-12139/sbin/sscamerad').read_bytes()
mod = Path('patch/9.3.0-12139/SurveillanceStation-x86_64-9.3.0-12139/sbin/sscamerad').read_bytes()
print('BASELINE_SHA256=' + hashlib.sha256(base).hexdigest())
print('MODIFIED_SHA256=' + hashlib.sha256(mod).hexdigest())
print(f'SIZE_BEFORE={len(base)} SIZE_AFTER={len(mod)}')
for off, size in [(0xB58A9, 2), (0xCFF2D, 4), (0xD6882, 6), (0xD688F, 2)]:
    print(f'{off:#x}: {base[off:off+size].hex()} -> {mod[off:off+size].hex()}')
diff = [i for i, (a, b) in enumerate(zip(base, mod)) if a != b]
print('DIFF_BYTES=' + str(len(diff)))
print('DIFF_POSITIONS=' + ','.join(hex(i) for i in diff))
PY
printf 'EXIT_STATUS=%d\n' "$?"
```

Literal output:

```text
BASELINE_SHA256=073cf6f19e977202aadf333767c03e527d9ccd162f5aa7a8899925fe0149d588
MODIFIED_SHA256=055e2796f1958b6729ed61c29a547dfd599d35e508b7e6c2c86bd0cee740e7bf
SIZE_BEFORE=1209267 SIZE_AFTER=1209267
0xb58a9: 751d -> eb45
0xcff2d: 0a442423 -> 0a442423
0xd6882: 81feaf040000 -> 81feaf040000
0xd688f: 7e3f -> 7e3f
DIFF_BYTES=2
DIFF_POSITIONS=0xb58a9,0xb58aa
EXIT_STATUS=0
```

`0xCFF2D` now disassembles as `or al, byte ptr [rsp+0x23]`, followed by
`MediaBlock::SetAVC1(bool)` and `MP4Stream::InputData`. The only remaining differences
from the official `sscamerad` are the two bytes implementing the `0xB58A9 -> 0xB58F0`
normal-path jump.

## 4. Fisheye runtime sample

Input fixture (not stored in the repository):

```text
/Users/zac/Downloads/Living room-20260830-102738.mp4
```

Commands:

```bash
FILE='/Users/zac/Downloads/Living room-20260830-102738.mp4'
printf 'SHA256='
shasum -a 256 "$FILE" | awk '{print $1}'
ffprobe -v error -count_frames -select_streams v:0 \
  -show_entries stream=codec_name,profile,codec_tag_string,width,height,avg_frame_rate,bit_rate,nb_frames,nb_read_frames,extradata_size \
  -of default=nw=1 "$FILE"
python3 - "$FILE" <<'PY'
from pathlib import Path
import struct
import sys
data = Path(sys.argv[1]).read_bytes()
offset = data.find(b'avcC')
size = struct.unpack('>I', data[offset-4:offset])[0]
print('AVCC=' + data[offset+4:offset-4+size].hex())
PY
ffmpeg -hide_banner -v error -err_detect explode -i "$FILE" -map 0:v:0 -f null -
printf 'FFMPEG_EXIT_STATUS=%d\n' "$?"
```

Literal output:

```text
SHA256=0d77ef637ad2e745dc3f3f477b6b73af572b58ec1793ee69961902249bc3cafe
codec_name=h264
profile=High
codec_tag_string=avc1
width=4000
height=3000
avg_frame_rate=499499/25050
bit_rate=14019661
nb_frames=499
nb_read_frames=499
extradata_size=7
AVCC=014d401effe000
FFMPEG_EXIT_STATUS=0
```

The file body is decodable, while the seven-byte `avcC` contains zero SPS/PPS and does
not describe the actual High@5.1 stream. This supports testing the AVC1 initialization
path but does not prove the `0xCFF2D` runtime inputs.

## 5. Corrected payload verification

Command:

```bash
support/9.3.0-12139-x86_64/verify.sh
rc=$?
echo "EXIT_STATUS=$rc"
exit "$rc"
```

Literal output:

```text
OK lib/libssutils.so: size=6463749 changed_bytes=63 sha256=1a1da8e6b161474e7693553f774e23df9542a98cd00929c8b789c77f6a1231e5
OK lib/libssffmpegutils.so: size=487984 changed_bytes=0 sha256=4dab20d159402d6b66696ac16cd4748d76f66c1a30ec7d7345c2347a2761fe66
OK sbin/sscmshostd: size=409715 changed_bytes=0 sha256=7654d6660c0d5bfd74d13e38de76cb67d1a10c4e05090164344adb68f26da0e9
OK sbin/sscamerad: size=1209267 changed_bytes=2 sha256=055e2796f1958b6729ed61c29a547dfd599d35e508b7e6c2c86bd0cee740e7bf
OK sbin/sscored: size=46033 changed_bytes=7 sha256=b8985f191a32776be1d3443d783fe431165b654e68f00a17a3a5037623b9b316
OK sbin/ssdaemonmonitord: size=95643 changed_bytes=1 sha256=04748b34b631476715f45c971e6ef1994cbea0dd51f4efa94122a5007863029c
OK sbin/ssexechelperd: size=132563 changed_bytes=0 sha256=5909312180fce8ee604f1135acd3e447f260a6e7f572340a7a217730b5cd2ab4
OK sbin/ssroutined: size=215643 changed_bytes=11 sha256=8578d6c559977d9a1205b649a94128dd2ff3b3a5d38c36e7097b649b1657caf3
OK sbin/ssmessaged: size=309659 changed_bytes=3 sha256=a0c34be56bf864a79bdbd413d20790ff905d9f588307060e8959a67331fd72c2
OK sbin/sswebstreamd: size=470347 changed_bytes=5 sha256=73cbaa2b03028e3153c5fb9e05b57fd85f38fbafcfb36da562ef9d750549a7b0
OK SHA256SUMS: patch/9.3.0-12139/SurveillanceStation-x86_64-9.3.0-12139/SHA256SUMS
OK activated.sh version-specific resolver payload: 9.3.0-12139 x86_64 standard (10 files)
OK activated.sh selector fixtures: standard=10, DVA/other versions/ARM=9; guarded required-file preflight precedes stop
OK support artifacts: BASELINE_SHA256SUMS MODIFIED_SHA256SUMS BINARY_DIFF.tsv
OK sscmshostd guard: official SyncToFile implementation preserved
OK sscamerad regression guard: normal-path target=0xb58f0, official long-run AVC1 fallback restored, 1200-second timeout intact
OK sswebstreamd black-screen guard: blMux parser target=0x2f7c5, original 93600-second comparison bytes preserved but bypassed
OK sswebstreamd backup cycle: first backup preserved across repeat install and restored on uninstall
== actual selector fixtures ==
OK 9.3.0-12139:x86_64: files=10 last=sbin/sswebstreamd
OK 9.3.0-12139:x86_64:_DVA3219 files=9 last=sbin/ssmessaged
OK 9.3.0-12139:x86_64:_DVA3221 files=9 last=sbin/ssmessaged
OK 9.3.0-12139:x86_64:_openvino files=9 last=sbin/ssmessaged
OK 9.2.5-11979:x86_64: files=9 last=sbin/ssmessaged
OK 9.3.0-12139:armv8: files=9 last=sbin/ssmessaged

== empty required list with nounset ==
NOUNSET_EMPTY_EXIT_STATUS=0

== missing required file preflight ==
Error: required 12139 x86_64 patch file missing or empty: sbin/sswebstreamd
MISSING_EXIT_STATUS=1

== complete required file preflight ==
COMPLETE_EXIT_STATUS=0
OK support verification complete
EXIT_STATUS=0
```

The verifier also checks exact manifest-only byte differences, unchanged file sizes, x86-64 ELF headers, the global/version-specific installer lists, required-file preflight order, six selector fixtures, all three support listings, both `sscamerad` guards, the `sswebstreamd` jump target, and a repeated-install/uninstall backup simulation.

## 6. Literal modified bytes

Command:

```bash
python3 - <<'PY'
import json
from pathlib import Path
m = json.loads(Path('support/9.3.0-12139-x86_64/patch-manifest.json').read_text())
root = Path(m['output_root'])
for file in m['files']:
    data = (root / file['path']).read_bytes()
    for patch in file.get('patches', []):
        off = int(patch['offset'], 0)
        size = len(bytes.fromhex(patch['replacement']))
        print(f"OK {file['path']}@{off:#x}={data[off:off+size].hex()}")
PY
printf 'EXIT_STATUS=%d\n' "$?"
```

Literal output:

```text
OK lib/libssutils.so@0x26eb70=31c0c3
OK lib/libssutils.so@0x27034f=7d
OK lib/libssutils.so@0x270452=7d
OK lib/libssutils.so@0x27053e=31c0909090
OK lib/libssutils.so@0x2739f3=7d
OK lib/libssutils.so@0x589db8=73796e6f6c6f67792e
OK lib/libssutils.so@0x589dc2=6f6d000000000000000000000000
OK lib/libssutils.so@0x589e08=3139322e3136382e3235302e3235300000000000000000000000000000
OK sbin/sscamerad@0xb58a9=eb45
OK sbin/sscored@0x4e14=e957ffffff90
OK sbin/sscored@0x6390=31c0c3
OK sbin/ssdaemonmonitord@0x7816=00
OK sbin/ssroutined@0x18af2=909090909090
OK sbin/ssroutined@0x1936b=e988f7ffff90
OK sbin/ssmessaged@0x11c80=31c0c3
OK sbin/sswebstreamd@0x2f363=e95d04000090
EXIT_STATUS=0
```

There are no modified bytes in `sscmshostd` after the correction. `sscamerad@0xCFF2D` is also no longer listed because it now retains the official bytes `0A 44 24 23`.

## 7. Rollback and reapply

Fixture: `/tmp/ss12139-fisheye.FI9OKr`

Commands:

```bash
set -euo pipefail
FIXTURE=$(mktemp -d /tmp/ss12139-fisheye.XXXXXX)
mkdir -p "$FIXTURE/patch/9.3.0-12139"
cp -a \
  patch/9.3.0-12139/SurveillanceStation-x86_64-9.3.0-12139 \
  "$FIXTURE/patch/9.3.0-12139/"
echo "FIXTURE=$FIXTURE"
support/9.3.0-12139-x86_64/rollback.sh "$FIXTURE"
support/9.3.0-12139-x86_64/reapply.sh "$FIXTURE"
diff -qr \
  patch/9.3.0-12139/SurveillanceStation-x86_64-9.3.0-12139 \
  "$FIXTURE/patch/9.3.0-12139/SurveillanceStation-x86_64-9.3.0-12139"
echo 'OK ten-file rollback/reapply byte-identical'
printf 'EXIT_STATUS=%d\n' "$?"
```

Literal output:

```text
FIXTURE=/tmp/ss12139-fisheye.FI9OKr
OK rollback: patch/9.3.0-12139/SurveillanceStation-x86_64-9.3.0-12139 -> .rollback/9.3.0-12139-x86_64
OK reapply: .rollback/9.3.0-12139-x86_64 -> patch/9.3.0-12139/SurveillanceStation-x86_64-9.3.0-12139
OK ten-file rollback/reapply byte-identical
EXIT_STATUS=0
```

## Runtime boundary

This record is deterministic static verification. It does not claim a completed DSM deployment or prove that the `0xCFF2D` runtime condition fired. The supplied failure-period fisheye MP4 was independently verified as 499/499 decodable frames and was rendered successfully by the 12139 fisheye WebGL module. Closure requires both fisheye and both ordinary cameras to keep live preview and new-recording playback visible through the prior next-day failure point and the 93,600-second gate, while recording continues beyond 3,000 seconds with at least two MP4 rotations. Old-file playback is informational because this candidate cannot rewrite existing metadata. On a NAS, rollback must use this same ten-file `./activated.sh -r`; an older nine-file script will not restore `sswebstreamd_backup`.
