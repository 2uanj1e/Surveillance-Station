#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
TMP="$(mktemp -d /tmp/ss12139-installer-fixtures.XXXXXX)"
trap 'python3 -c "import shutil,sys; shutil.rmtree(sys.argv[1])" "${TMP}"' EXIT

python3 - "${ROOT}/activated.sh" "${TMP}" <<'PY'
import sys
from pathlib import Path

script = Path(sys.argv[1]).read_text(encoding="utf-8")
tmp = Path(sys.argv[2])

start = script.index("PATCH_FILES=(\n")
end = script.index('\necho "Info: Found ${SS_NAME}"', start)
(tmp / "selector.sh").write_text(script[start:end] + "\n", encoding="utf-8")

marker = '  if [ "${#REQUIRED_PATCH_FILES[@]}" -gt 0 ]; then\n'
start = script.index(marker)
done = script.index("    done\n", start) + len("    done\n")
end = script.index("  fi\n", done) + len("  fi\n")
(tmp / "preflight.sh").write_text(script[start:end], encoding="utf-8")
PY

echo "== actual selector fixtures =="
fixtures=(
  "9.3.0-12139 x86_64 EMPTY 10"
  "9.3.0-12139 x86_64 _DVA3219 9"
  "9.3.0-12139 x86_64 _DVA3221 9"
  "9.3.0-12139 x86_64 _openvino 9"
  "9.2.5-11979 x86_64 EMPTY 9"
  "9.3.0-12139 armv8 EMPTY 9"
)
for fixture in "${fixtures[@]}"; do
  read -r version arch suffix expected <<< "${fixture}"
  [[ "${suffix}" == "EMPTY" ]] && suffix=""
  output="$(bash -c '
    set -euo pipefail
    VERSION="$1"; ARCH="$2"; SUFFIX="$3"
    source "$4/selector.sh"
    index=$((${#PATCH_FILES[@]} - 1))
    printf "%s:%s:%s files=%d last=%s" \
      "$VERSION" "$ARCH" "$SUFFIX" "${#PATCH_FILES[@]}" "${PATCH_FILES[$index]}"
  ' _ "${version}" "${arch}" "${suffix}" "${TMP}")"
  count="${output#*files=}"
  count="${count%% *}"
  [[ "${count}" == "${expected}" ]]
  echo "OK ${output}"
done

echo
echo "== empty required list with nounset =="
bash -c '
  set -euo pipefail
  VERSION="9.2.5-11979"; ARCH="x86_64"; SUFFIX=""
  SS_NAME="SurveillanceStation-x86_64-9.2.5-11979"
  WORK_PATH="$1"; ISDL=false
  source "$2/selector.sh"
  source "$2/preflight.sh"
' _ "${TMP}/nounset-empty" "${TMP}"
echo "NOUNSET_EMPTY_EXIT_STATUS=0"

echo
echo "== missing required file preflight =="
mkdir -p "${TMP}/missing"
set +e
missing_output="$(bash -c '
  set -euo pipefail
  WORK_PATH="$1"
  VERSION="9.3.0-12139"
  ARCH="x86_64"
  SUFFIX=""
  SS_NAME="SurveillanceStation-x86_64-9.3.0-12139"
  ISDL=false
  source "$2/selector.sh"
  for file in "${REQUIRED_PATCH_FILES[@]}"; do
    [[ "$file" == "sbin/sswebstreamd" ]] && continue
    target="${WORK_PATH}/patch/${VERSION}/${SS_NAME}/${file}"
    mkdir -p "$(dirname "$target")"
    printf x > "$target"
  done
  source "$2/preflight.sh"
' _ "${TMP}/missing" "${TMP}" 2>&1)"
missing_rc=$?
set -e
[[ "${missing_rc}" == "1" ]]
echo "${missing_output}"
echo "MISSING_EXIT_STATUS=${missing_rc}"

echo
echo "== complete required file preflight =="
complete_root="${TMP}/complete"
bash -c '
  set -euo pipefail
  WORK_PATH="$1"
  VERSION="9.3.0-12139"
  ARCH="x86_64"
  SUFFIX=""
  SS_NAME="SurveillanceStation-x86_64-9.3.0-12139"
  ISDL=false
  source "$2/selector.sh"
  for file in "${REQUIRED_PATCH_FILES[@]}"; do
    target="${WORK_PATH}/patch/${VERSION}/${SS_NAME}/${file}"
    mkdir -p "$(dirname "$target")"
    printf x > "$target"
  done
  source "$2/preflight.sh"
' _ "${complete_root}" "${TMP}"
echo "COMPLETE_EXIT_STATUS=0"
