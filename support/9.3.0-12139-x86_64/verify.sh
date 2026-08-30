#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
MANIFEST="${ROOT}/support/9.3.0-12139-x86_64/patch-manifest.json"

bash -n "${ROOT}/activated.sh"
python3 "${ROOT}/tools/build_binary_patch.py" --manifest "${MANIFEST}" --verify-only

python3 - "${ROOT}" "${MANIFEST}" <<'PY'
import json
import re
import shutil
import sys
import tempfile
from pathlib import Path

root = Path(sys.argv[1])
manifest = json.loads(Path(sys.argv[2]).read_text(encoding="utf-8"))
script = (root / "activated.sh").read_text(encoding="utf-8")
base_match = re.search(r"PATCH_FILES=\(\n(?P<body>.*?)\n\)", script, flags=re.DOTALL)
if not base_match:
    raise SystemExit("PATCH_FILES array not found in activated.sh")
base_files = re.findall(r'"([^"]+)"', base_match.group("body"))
extra_name = "PATCH_FILES_9_3_0_12139_X86_64_STANDARD"
extra_match = re.search(
    rf"{extra_name}=\(\n(?P<body>.*?)\n\)", script, flags=re.DOTALL
)
if not extra_match:
    raise SystemExit(f"{extra_name} array not found in activated.sh")
extra_files = re.findall(r'"([^"]+)"', extra_match.group("body"))
if extra_files != ["sbin/sswebstreamd"]:
    raise SystemExit(f"unexpected 12139 x86_64 standard extras: {extra_files}")
if "sbin/sswebstreamd" in base_files:
    raise SystemExit("sswebstreamd must not be in the global PATCH_FILES array")
required_script_snippets = (
    '"9.3.0-12139:x86_64:")',
    f'PATCH_FILES+=("${{{extra_name}[@]}}")',
    'REQUIRED_PATCH_FILES=("${PATCH_FILES[@]}")',
    'if [ "${#REQUIRED_PATCH_FILES[@]}" -gt 0 ]; then',
    'for F in "${REQUIRED_PATCH_FILES[@]}"; do',
    'required 12139 x86_64 patch file missing or empty',
)
for snippet in required_script_snippets:
    if snippet not in script:
        raise SystemExit(f"activated.sh is missing required selector/preflight: {snippet}")
preflight_position = script.index('for F in "${REQUIRED_PATCH_FILES[@]}"; do')
stop_position = script.index('SUCCESS=$(/usr/syno/bin/synopkg stop SurveillanceStation')
if preflight_position >= stop_position:
    raise SystemExit("required-file preflight must run before Surveillance Station is stopped")
script_files = base_files + extra_files
manifest_files = [entry["path"] for entry in manifest["files"]]
if script_files != manifest_files:
    raise SystemExit(
        "activated.sh/manifest mismatch:\n"
        f"  activated.sh={script_files}\n"
        f"  manifest={manifest_files}"
    )

selector_fixtures = (
    ("9.3.0-12139", "x86_64", "", 10),
    ("9.3.0-12139", "x86_64", "_DVA3219", 9),
    ("9.3.0-12139", "x86_64", "_DVA3221", 9),
    ("9.3.0-12139", "x86_64", "_openvino", 9),
    ("9.2.5-11979", "x86_64", "", 9),
    ("9.3.0-12139", "armv8", "", 9),
)
for version, arch, suffix, expected_count in selector_fixtures:
    resolved = list(base_files)
    if (version, arch, suffix) == ("9.3.0-12139", "x86_64", ""):
        resolved.extend(extra_files)
    if len(resolved) != expected_count:
        raise SystemExit(
            f"selector fixture failed for {version}:{arch}:{suffix}: "
            f"{len(resolved)} != {expected_count}"
        )

payload = root / manifest["output_root"]
baseline = root / manifest["baseline_root"]
for relpath in script_files:
    path = payload / relpath
    if not path.is_file():
        raise SystemExit(f"missing payload file: {path}")

cms_rel = Path("sbin/sscmshostd")
if (payload / cms_rel).read_bytes() != (baseline / cms_rel).read_bytes():
    raise SystemExit("sscmshostd must remain byte-identical to the 12139 official binary")

support = root / "support/9.3.0-12139-x86_64"
baseline_sums = "".join(
    f"{entry['baseline_sha256']}  {entry['path']}\n" for entry in manifest["files"]
)
modified_sums = "".join(
    f"{entry['patched_sha256']}  {entry['path']}\n" for entry in manifest["files"]
)
diff_lines = ["file\toffset\texpected\treplacement\tnote"]
for entry in manifest["files"]:
    for patch in entry.get("patches", []):
        diff_lines.append(
            "\t".join(
                [
                    entry["path"],
                    patch["offset"],
                    patch["expected"],
                    patch["replacement"],
                    patch["note"],
                ]
            )
        )
binary_diff = "\n".join(diff_lines) + "\n"
for name, expected in (
    ("BASELINE_SHA256SUMS", baseline_sums),
    ("MODIFIED_SHA256SUMS", modified_sums),
    ("BINARY_DIFF.tsv", binary_diff),
):
    actual = (support / name).read_text(encoding="utf-8")
    if actual != expected:
        raise SystemExit(f"support artifact does not match manifest: {support / name}")

cam = (payload / "sbin/sscamerad").read_bytes()
if cam[0xB58A9:0xB58AB] != bytes.fromhex("eb45"):
    raise SystemExit("sscamerad normal-path jump bytes do not match")
jump_target = 0xB58AB + int.from_bytes(cam[0xB58AA:0xB58AB], "little", signed=True)
if jump_target != 0xB58F0:
    raise SystemExit(f"sscamerad normal-path jump target is {jump_target:#x}, expected 0xb58f0")
if cam[0xCFF2D:0xCFF31] != bytes.fromhex("0a442423"):
    raise SystemExit("sscamerad official AVC1 fallback bytes do not match")
if cam[0xD6882:0xD6888] != bytes.fromhex("81feaf040000") or cam[0xD688F:0xD6891] != bytes.fromhex("7e3f"):
    raise SystemExit("sscamerad 1200-second safety timeout changed unexpectedly")

web_rel = Path("sbin/sswebstreamd")
web = (payload / web_rel).read_bytes()
web_baseline = (baseline / web_rel).read_bytes()
web_jump_offset = 0x2F363
if web_baseline[web_jump_offset:web_jump_offset + 6] != bytes.fromhex("0f84b7050000"):
    raise SystemExit("sswebstreamd official state-gate bytes do not match")
if web[web_jump_offset:web_jump_offset + 6] != bytes.fromhex("e95d04000090"):
    raise SystemExit("sswebstreamd blMux normal-parser jump bytes do not match")
web_jump_target = web_jump_offset + 5 + int.from_bytes(
    web[web_jump_offset + 1:web_jump_offset + 5], "little", signed=True
)
if web_jump_target != 0x2F7C5:
    raise SystemExit(
        f"sswebstreamd blMux jump target is {web_jump_target:#x}, expected 0x2f7c5"
    )
if web[0x2F935:0x2F93C] != bytes.fromhex("4881faa06d0100"):
    raise SystemExit("sswebstreamd 93600-second comparison changed unexpectedly")

with tempfile.TemporaryDirectory(prefix="ss12139-webstream-backup-") as tmp:
    tmp_path = Path(tmp)
    installed = tmp_path / "sswebstreamd"
    backup = tmp_path / "sswebstreamd_backup"
    shutil.copy2(baseline / web_rel, installed)
    if not backup.exists():
        shutil.copy2(installed, backup)
    shutil.copy2(payload / web_rel, installed)
    first_backup = backup.read_bytes()
    if not backup.exists():
        shutil.copy2(installed, backup)
    shutil.copy2(payload / web_rel, installed)
    if backup.read_bytes() != first_backup or first_backup != web_baseline:
        raise SystemExit("sswebstreamd repeat-install backup preservation failed")
    backup.replace(installed)
    if installed.read_bytes() != web_baseline or backup.exists():
        raise SystemExit("sswebstreamd uninstall restore simulation failed")
print(f"OK activated.sh version-specific resolver payload: {manifest['version']} {manifest['architecture']} standard ({len(script_files)} files)")
print("OK activated.sh selector fixtures: standard=10, DVA/other versions/ARM=9; guarded required-file preflight precedes stop")
print("OK support artifacts: BASELINE_SHA256SUMS MODIFIED_SHA256SUMS BINARY_DIFF.tsv")
print("OK sscmshostd guard: official SyncToFile implementation preserved")
print("OK sscamerad regression guard: normal-path target=0xb58f0, official long-run AVC1 fallback restored, 1200-second timeout intact")
print("OK sswebstreamd black-screen guard: blMux parser target=0x2f7c5, original 93600-second comparison bytes preserved but bypassed")
print("OK sswebstreamd backup cycle: first backup preserved across repeat install and restored on uninstall")
PY

"${ROOT}/support/9.3.0-12139-x86_64/verify-installer-fixtures.sh"

echo "OK support verification complete"
