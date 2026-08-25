# Verification record — 9.3.0-12139 x86_64

- Date: 2026-08-25 (Asia/Shanghai)
- Local branch: `codex/audit-12139-hidden-checks`
- Upstream merged input: `29490de0b383d91936c712d58cc15e7e510a7529`
- Official input: `official/9.3.0-12139/SurveillanceStation-x86_64-9.3.0-12139`
- Corrected output: `patch/9.3.0-12139/SurveillanceStation-x86_64-9.3.0-12139`
- Full audit: `support/9.3.0-12139-x86_64/AUDIT-ALL-ELF.md`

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

## 2. Corrected payload verification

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
OK sbin/sscamerad: size=1209267 changed_bytes=6 sha256=616d97a0e86f120fb0b80ec176fca9384f02cb7d3d596a13e760a9b7a1009861
OK sbin/sscored: size=46033 changed_bytes=7 sha256=b8985f191a32776be1d3443d783fe431165b654e68f00a17a3a5037623b9b316
OK sbin/ssdaemonmonitord: size=95643 changed_bytes=1 sha256=04748b34b631476715f45c971e6ef1994cbea0dd51f4efa94122a5007863029c
OK sbin/ssexechelperd: size=132563 changed_bytes=0 sha256=5909312180fce8ee604f1135acd3e447f260a6e7f572340a7a217730b5cd2ab4
OK sbin/ssroutined: size=215643 changed_bytes=11 sha256=8578d6c559977d9a1205b649a94128dd2ff3b3a5d38c36e7097b649b1657caf3
OK sbin/ssmessaged: size=309659 changed_bytes=3 sha256=a0c34be56bf864a79bdbd413d20790ff905d9f588307060e8959a67331fd72c2
OK SHA256SUMS: patch/9.3.0-12139/SurveillanceStation-x86_64-9.3.0-12139/SHA256SUMS
OK activated.sh resolver payload: 9.3.0-12139 x86_64 (9 files)
OK support artifacts: BASELINE_SHA256SUMS MODIFIED_SHA256SUMS BINARY_DIFF.tsv
OK sscmshostd guard: official SyncToFile implementation preserved
OK sscamerad regression guard: normal-path target=0xb58f0, real IsAVC1 preserved, 1200-second timeout intact
OK support verification complete
EXIT_STATUS=0
```

The verifier also checks exact manifest-only byte differences, unchanged file sizes, x86-64 ELF headers, `activated.sh`/manifest file-list equality, all three support listings, the `sscamerad` jump target, the AVC1 path, and the unchanged 1,200-second timeout.

## 3. Literal modified bytes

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
OK sbin/sscamerad@0xcff2d=90909090
OK sbin/sscored@0x4e14=e957ffffff90
OK sbin/sscored@0x6390=31c0c3
OK sbin/ssdaemonmonitord@0x7816=00
OK sbin/ssroutined@0x18af2=909090909090
OK sbin/ssroutined@0x1936b=e988f7ffff90
OK sbin/ssmessaged@0x11c80=31c0c3
EXIT_STATUS=0
```

There are no modified bytes in `sscmshostd` after the correction.

## 4. Rollback and reapply

Fixture: `/tmp/ss12139-audit.0vO5Xu`

Commands:

```bash
support/9.3.0-12139-x86_64/rollback.sh /tmp/ss12139-audit.0vO5Xu
support/9.3.0-12139-x86_64/reapply.sh /tmp/ss12139-audit.0vO5Xu
diff -qr \
  patch/9.3.0-12139/SurveillanceStation-x86_64-9.3.0-12139 \
  /tmp/ss12139-audit.0vO5Xu/patch/9.3.0-12139/SurveillanceStation-x86_64-9.3.0-12139
```

Literal output:

```text
OK rollback: patch/9.3.0-12139/SurveillanceStation-x86_64-9.3.0-12139 -> .rollback/9.3.0-12139-x86_64
OK reapply: .rollback/9.3.0-12139-x86_64 -> patch/9.3.0-12139/SurveillanceStation-x86_64-9.3.0-12139
OK corrected rollback/reapply byte-identical
EXIT_STATUS=0
```

## Runtime boundary

This record is deterministic static verification. It does not claim a completed DSM deployment. Live closure still requires package start success, installed hashes, CMS cache refresh beyond 3,600 seconds, camera availability, recording beyond 3,000 seconds, at least two MP4 rotations, playback on both sides of the old boundary, and no recurrence of the logged I-frame/header-reservation error. On a NAS, `./activated.sh -r` remains the package-file rollback path.
