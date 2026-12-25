#!/usr/bin/env bash
# Run only on an Ubuntu x64 runner. Never grant this step write credentials.
set -euo pipefail
cd "$RUNNER_TEMP"
download() {
  curl --proto '=https' --proto-redir '=https' -fLsS --retry 2 --max-time 60 "$1" -o "$2"
  printf '%s  %s\n' "$3" "$2" | sha256sum --check
}
gh_archive=gh_2.108.0_linux_amd64
download "https://github.com/cli/cli/releases/download/v2.108.0/$gh_archive.tar.gz" gh.tar.gz \
  09e70fd99387e52be0194131aafbac111d3404970ccc0a936f77654bba5f691e
tar xzf gh.tar.gz "$gh_archive/bin/gh"
echo "$RUNNER_TEMP/$gh_archive/bin" >> "$GITHUB_PATH"
if [[ "$1" == public ]]; then
  base=https://raw.githubusercontent.com/openai/skills/49f948faa9258a0c61caceaf225e179651397431/skills/.system/skill-installer/scripts
  download "$base/install-skill-from-github.py" install-skill-from-github.py \
    0fbbd36e8ea294442c0bd48d6f610a2e8656216bfef5c322f1dcf448ef2f09f1
  download "$base/github_utils.py" github_utils.py \
    61c1bbe2ae217433b4b6f9f09f21aca4df52c12598068343ade719f706e4859b
fi
