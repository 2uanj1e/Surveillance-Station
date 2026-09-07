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
assert end < script.index("  SUCCESS=$(/usr/syno/bin/synopkg stop SurveillanceStation")
(tmp / "preflight.sh").write_text(script[start:end], encoding="utf-8")
PY

echo "== actual selector fixtures =="
fixtures=(
  "9.3.0-12139 x86_64 EMPTY 11"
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
    if [[ "$VERSION:$ARCH:$SUFFIX" == "9.3.0-12139:x86_64:" ]]; then
      [[ "${PATCH_FILES[9]}" == "sbin/sswebstreamd" ]]
      [[ "${PATCH_FILES[10]}" == "lib/libsslive555.so" ]]
      [[ "${REQUIRED_PATCH_FILES[*]}" == "${PATCH_FILES[*]}" ]]
    else
      [[ "${#REQUIRED_PATCH_FILES[@]}" == "0" ]]
    fi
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
echo "== each missing version-specific file fails before stop =="
for missing_file in "sbin/sswebstreamd" "lib/libsslive555.so"; do
  missing_root="${TMP}/missing-${missing_file##*/}"
  mkdir -p "${missing_root}"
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
    [[ "$file" == "$3" ]] && continue
    target="${WORK_PATH}/patch/${VERSION}/${SS_NAME}/${file}"
    mkdir -p "$(dirname "$target")"
    printf x > "$target"
  done
  source "$2/preflight.sh"
  touch "$WORK_PATH/stop-reached"
' _ "${missing_root}" "${TMP}" "${missing_file}" 2>&1)"
  missing_rc=$?
  set -e
  [[ "${missing_rc}" == "1" ]]
  [[ "${missing_output}" == "Error: required 12139 x86_64 patch file missing or empty: ${missing_file}" ]]
  [[ ! -e "${missing_root}/stop-reached" ]]
  echo "${missing_output}"
  echo "MISSING_FILE=${missing_file} EXIT_STATUS=${missing_rc} STOP_REACHED=false"
done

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
  touch "$WORK_PATH/stop-reached"
' _ "${complete_root}" "${TMP}"
[[ -f "${complete_root}/stop-reached" ]]
echo "COMPLETE_EXIT_STATUS=0 STOP_BOUNDARY_REACHED=true"
