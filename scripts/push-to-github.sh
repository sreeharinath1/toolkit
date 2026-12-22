#!/usr/bin/env bash
# For use with the downloadable ZIP: overlay files into a fresh feature branch.
set -Eeuo pipefail
SOURCE_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
REPOSITORY="${TOOLKIT_REPO_URL:-https://github.com/sreeharinath1/toolkit.git}"
BRANCH="${1:-feat/learning-toolkit-upgrade}"
TEMP_DIR="$(mktemp -d)"
trap 'rm -rf "$TEMP_DIR"' EXIT
git clone "$REPOSITORY" "$TEMP_DIR/repo"
if git -C "$TEMP_DIR/repo" show-ref --verify --quiet "refs/remotes/origin/$BRANCH"; then
  git -C "$TEMP_DIR/repo" switch -c "$BRANCH" --track "origin/$BRANCH"
else
  git -C "$TEMP_DIR/repo" switch -c "$BRANCH"
fi
cp -a "$SOURCE_DIR/README.md" "$TEMP_DIR/repo/README.md"
cp -a "$SOURCE_DIR/.gitignore" "$TEMP_DIR/repo/.gitignore"
mkdir -p "$TEMP_DIR/repo/.github" "$TEMP_DIR/repo/devops-tools" "$TEMP_DIR/repo/scripts"
cp -a "$SOURCE_DIR/.github/." "$TEMP_DIR/repo/.github/"
cp -a "$SOURCE_DIR/devops-tools/." "$TEMP_DIR/repo/devops-tools/"
cp -a "$SOURCE_DIR/scripts/." "$TEMP_DIR/repo/scripts/"
git -C "$TEMP_DIR/repo" add README.md .gitignore .github devops-tools scripts
git -C "$TEMP_DIR/repo" reset -q -- devops-tools/.env 2>/dev/null || true
git -C "$TEMP_DIR/repo" diff --cached --check
if git -C "$TEMP_DIR/repo" diff --cached --quiet; then echo 'No changes to push.'; exit 0; fi
git -C "$TEMP_DIR/repo" commit -m 'feat: upgrade DevOps EC2 learning toolkit and documentation'
git -C "$TEMP_DIR/repo" push -u origin "$BRANCH"
