# Verification — local AVC-state integrity candidate (2026-09-07)

- Branch: `codex/fix-12139-avc-state-integrity`.
- Baseline commit: `e198018c1f04b1af8d60192c76d96fef42b0793b`.
- Methods: existing manifest builder, actual selector/preflight fixtures, pyelftools/Unicorn real-instruction checks, copied-file rollback.
- Scope: local only. Synthetic NAL fragments and explicit service hooks do not constitute a running DSM, disk I/O failure coverage, complete MP4 file generation or multiday recording validation.
- Machine results: `AVC_INTEGRITY_TEST_RESULTS.json`; dependency versions: `requirements-regression.txt`.
- The camera delta prevents the forced true flag. The library guard consumes/drops an already malformed empty-list block without indexing it; it does not recover that frame.

In each output block, the command's stdout/stderr is reproduced literally. The
final `EXIT_STATUS=...` line is process-return metadata appended by the recording
runner, not an extra line claimed to be printed by the listed command.

## 1. Reproducible payload byte/hash validation

Command (cwd: `/Users/zac/Documents/ChatGPT/Synolgoy surveillance station/Surveillance-Station`):

```sh
python3 tools/build_binary_patch.py --manifest support/9.3.0-12139-x86_64/patch-manifest.json --verify-only
```

Literal combined output:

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
OK sbin/sswebstreamd: size=470347 changed_bytes=5 sha256=73cbaa2b03028e3153c5fb9e05b57fd85f38fbafcfb36da562ef9d750549a7b0
OK lib/libsslive555.so: size=281251 changed_bytes=1 sha256=272e4beff7c436dd2d805128184b9264c55573a3e4d232543d3377aeba3b5a9a
OK SHA256SUMS: patch/9.3.0-12139/SurveillanceStation-x86_64-9.3.0-12139/SHA256SUMS
EXIT_STATUS=0
```

## 2. Static guards, selectors, missing-file boundaries and backup fixtures

Command (cwd: `/Users/zac/Documents/ChatGPT/Synolgoy surveillance station/Surveillance-Station`):

```sh
bash support/9.3.0-12139-x86_64/verify.sh
```

Literal combined output:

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
OK sbin/sswebstreamd: size=470347 changed_bytes=5 sha256=73cbaa2b03028e3153c5fb9e05b57fd85f38fbafcfb36da562ef9d750549a7b0
OK lib/libsslive555.so: size=281251 changed_bytes=1 sha256=272e4beff7c436dd2d805128184b9264c55573a3e4d232543d3377aeba3b5a9a
OK SHA256SUMS: patch/9.3.0-12139/SurveillanceStation-x86_64-9.3.0-12139/SHA256SUMS
OK activated.sh version-specific resolver payload: 9.3.0-12139 x86_64 standard (11 files)
OK activated.sh selector fixtures: standard=11, DVA/other versions/ARM=9; guarded required-file preflight precedes stop
OK support artifacts: BASELINE_SHA256SUMS MODIFIED_SHA256SUMS BINARY_DIFF.tsv
OK sscmshostd guard: official SyncToFile implementation preserved
OK sscamerad regression guard: normal-path target=0xb58f0, no flag-only AVC1 override, 1200-second timeout intact
OK mux integrity guard: empty AVC list skips index update, target=0x306f3, normal cleanup retained
OK MediaBlock fixture: official test input, excluded from installation list
OK sswebstreamd black-screen guard: blMux parser target=0x2f7c5, original 93600-second comparison bytes preserved but bypassed
OK both version-specific extras: first backups preserved across repeat install and restored on uninstall
== actual selector fixtures ==
OK 9.3.0-12139:x86_64: files=11 last=lib/libsslive555.so
OK 9.3.0-12139:x86_64:_DVA3219 files=9 last=sbin/ssmessaged
OK 9.3.0-12139:x86_64:_DVA3221 files=9 last=sbin/ssmessaged
OK 9.3.0-12139:x86_64:_openvino files=9 last=sbin/ssmessaged
OK 9.2.5-11979:x86_64: files=9 last=sbin/ssmessaged
OK 9.3.0-12139:armv8: files=9 last=sbin/ssmessaged

== empty required list with nounset ==
NOUNSET_EMPTY_EXIT_STATUS=0

== each missing version-specific file fails before stop ==
Error: required 12139 x86_64 patch file missing or empty: sbin/sswebstreamd
MISSING_FILE=sbin/sswebstreamd EXIT_STATUS=1 STOP_REACHED=false
Error: required 12139 x86_64 patch file missing or empty: lib/libsslive555.so
MISSING_FILE=lib/libsslive555.so EXIT_STATUS=1 STOP_REACHED=false

== complete required file preflight ==
COMPLETE_EXIT_STATUS=0 STOP_BOUNDARY_REACHED=true
OK support verification complete
EXIT_STATUS=0
```

## 3. Real-instruction isolated regression

Command (cwd: `/Users/zac/Documents/ChatGPT/Synolgoy surveillance station/Surveillance-Station`):

```sh
'/Users/zac/Documents/ChatGPT/Synolgoy surveillance station/outputs/2026-09-07-code-trace/tools/elf-venv/bin/python' tools/verify_avc_integrity.py --repo-root '/Users/zac/Documents/ChatGPT/Synolgoy surveillance station/Surveillance-Station' --output support/9.3.0-12139-x86_64/AVC_INTEGRITY_TEST_RESULTS.json
```

Literal combined output:

```text
PASS instruction_chain=64 guard_cleanup=16 raw_controls=2 zero_payload=8 total=90
Candidate camera SHA256 616d97a0e86f120fb0b80ec176fca9384f02cb7d3d596a13e760a9b7a1009861
Candidate mux SHA256 272e4beff7c436dd2d805128184b9264c55573a3e4d232543d3377aeba3b5a9a
Report: /Users/zac/Documents/ChatGPT/Synolgoy surveillance station/Surveillance-Station/support/9.3.0-12139-x86_64/AVC_INTEGRITY_TEST_RESULTS.json
EXIT_STATUS=0
```

## 4. Exact e198018 delta and reverse-byte identity

Command (cwd: `/Users/zac/Documents/ChatGPT/Synolgoy surveillance station/Surveillance-Station`):

```sh
python3 -c 'from pathlib import Path
import hashlib,subprocess
root=Path.cwd();rel='"'"'patch/9.3.0-12139/SurveillanceStation-x86_64-9.3.0-12139'"'"'
before=subprocess.check_output(['"'"'git'"'"','"'"'show'"'"','"'"'e198018:'"'"'+rel+'"'"'/sbin/sscamerad'"'"'])
after=(root/rel/'"'"'sbin/sscamerad'"'"').read_bytes()
assert hashlib.sha256(before).hexdigest()=='"'"'055e2796f1958b6729ed61c29a547dfd599d35e508b7e6c2c86bd0cee740e7bf'"'"'
positions=[i for i,(a,b) in enumerate(zip(before,after)) if a!=b]
assert positions==list(range(0xcff2d,0xcff31))
print('"'"'CAMERA_BASELINE_SHA256='"'"'+hashlib.sha256(before).hexdigest())
print('"'"'CAMERA_CANDIDATE_SHA256='"'"'+hashlib.sha256(after).hexdigest())
print('"'"'CAMERA_CHANGED_OFFSETS='"'"'+'"'"','"'"'.join(hex(i) for i in positions))
base=(root/'"'"'official/9.3.0-12139/SurveillanceStation-x86_64-9.3.0-12139/lib/libsslive555.so'"'"').read_bytes()
mux=(root/rel/'"'"'lib/libsslive555.so'"'"').read_bytes()
assert len(base)==len(mux)
positions=[i for i,(a,b) in enumerate(zip(base,mux)) if a!=b];assert positions==[0x30812]
print('"'"'MUX_BASELINE_SHA256='"'"'+hashlib.sha256(base).hexdigest())
print('"'"'MUX_CANDIDATE_SHA256='"'"'+hashlib.sha256(mux).hexdigest())
print('"'"'MUX_CHANGED_OFFSETS='"'"'+'"'"','"'"'.join(hex(i) for i in positions))
restored=bytearray(mux);restored[0x30810:0x30816]=base[0x30810:0x30816]
assert bytes(restored)==base
restored_cam=bytearray(after);restored_cam[0xcff2d:0xcff31]=before[0xcff2d:0xcff31]
assert bytes(restored_cam)==before
print('"'"'BINARY_REVERSE_IDENTITY=PASS'"'"')
'
```

Literal combined output:

```text
CAMERA_BASELINE_SHA256=055e2796f1958b6729ed61c29a547dfd599d35e508b7e6c2c86bd0cee740e7bf
CAMERA_CANDIDATE_SHA256=616d97a0e86f120fb0b80ec176fca9384f02cb7d3d596a13e760a9b7a1009861
CAMERA_CHANGED_OFFSETS=0xcff2d,0xcff2e,0xcff2f,0xcff30
MUX_BASELINE_SHA256=b1ffc9c169f58def1d293241e8d5ba84773f0cd74f9fb78de437a14608e0143a
MUX_CANDIDATE_SHA256=272e4beff7c436dd2d805128184b9264c55573a3e4d232543d3377aeba3b5a9a
MUX_CHANGED_OFFSETS=0x30812
BINARY_REVERSE_IDENTITY=PASS
EXIT_STATUS=0
```

## 5. Execute runnable payload rollback and reapply on independent copy

Command (cwd: `/Users/zac/Documents/ChatGPT/Synolgoy surveillance station/Surveillance-Station`):

```sh
python3 -c 'from pathlib import Path
import tempfile,shutil,subprocess
root=Path.cwd();rel=Path('"'"'patch/9.3.0-12139/SurveillanceStation-x86_64-9.3.0-12139'"'"')
with tempfile.TemporaryDirectory(prefix='"'"'ss-avc-rollback-'"'"') as temp:
 base=Path(temp);dst=base/rel;dst.parent.mkdir(parents=True,exist_ok=True);shutil.copytree(root/rel,dst)
 original={str(p.relative_to(dst)):p.read_bytes() for p in dst.rglob('"'"'*'"'"') if p.is_file()}
 for script in ['"'"'rollback.sh'"'"','"'"'reapply.sh'"'"']:
  subprocess.run(['"'"'bash'"'"',str(root/'"'"'support/9.3.0-12139-x86_64'"'"'/script),str(base)],check=True)
 restored={str(p.relative_to(dst)):p.read_bytes() for p in dst.rglob('"'"'*'"'"') if p.is_file()}
 assert original==restored
 print('"'"'ELEVEN_FILE_PAYLOAD_ROLLBACK_REAPPLY=BYTE_IDENTICAL'"'"')
'
```

Literal combined output:

```text
OK rollback: patch/9.3.0-12139/SurveillanceStation-x86_64-9.3.0-12139 -> .rollback/9.3.0-12139-x86_64
OK reapply: .rollback/9.3.0-12139-x86_64 -> patch/9.3.0-12139/SurveillanceStation-x86_64-9.3.0-12139
ELEVEN_FILE_PAYLOAD_ROLLBACK_REAPPLY=BYTE_IDENTICAL
EXIT_STATUS=0
```

## 6. Whitespace/error marker check

Command (cwd: `/Users/zac/Documents/ChatGPT/Synolgoy surveillance station/Surveillance-Station`):

```sh
git diff --check
```

Literal combined output:

```text

EXIT_STATUS=0
```

## Remaining validation and rollback limits

No new NAS deployment, live field trace, closed fisheye recording or multiday result is claimed. DoMuxWrite is intercepted as successful in the instruction regression; arbitrary storage-write failures remain unhandled by this candidate. UpdateHeaderInfo is counted on entry, not emulated as a full MP4 table writer. Synthetic NAL contents are for framing/control-flow tests, not valid standalone camera pictures.

The camera binary equals 9cb56e2, whose earlier fisheye issue is not automatically proved fixed. The new library guard plus new regression cases close a narrower demonstrated state inconsistency. Old corrupted recordings remain unchanged.

The runnable local payload rollback/reapply was executed on a copy. NAS uninstallation uses this candidate's 11-file activated.sh -r after verifying the backup identities; older scripts omit the new library. Those historical on-device backups were not validated here.
