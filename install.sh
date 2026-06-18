#!/usr/bin/env bash
set -euo pipefail

repo_root="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
mode="install"
dry_run=0
delete_extra=0
codex_mode=0
list_only=0
target_dir=""

usage() {
  cat <<'EOF'
Install or pull l2-agent-hub assets.

Usage:
  ./install.sh --list
  ./install.sh install <target-repo-or-github-dir> [options]
  ./install.sh pull <target-repo-or-github-dir> [options]
  ./install.sh <target-repo-or-github-dir> [options]

Modes:
  install      Copy ./agents, ./prompts, ./skills into <target>/.github and CONTEXT.md into <target>
  pull         Copy <target>/.github/{agents,prompts,skills} and <target>/CONTEXT.md back into this repo

Options:
  --target DIR  Target repo root, or the .github directory itself
  --codex       Also install Codex-facing AGENTS.md and a root skills/ mirror
  --list        List bundled skills and role agents
  --delete      Delete files at the destination that do not exist at the source
  --dry-run     Print rsync actions without copying
  -h, --help    Show this help text

Examples:
  ./install.sh install ~/Matrix/tl-test-new --codex
  ./install.sh install ~/Matrix/tl-test-new --delete
  ./install.sh pull ~/Matrix/tl-test-new
  ./install.sh pull ~/Matrix/tl-test-new/.github --dry-run
EOF
}

expand_path() {
  local path="$1"
  case "$path" in
    "~") printf '%s\n' "$HOME" ;;
    "~/"*) printf '%s/%s\n' "$HOME" "${path#~/}" ;;
    *) printf '%s\n' "$path" ;;
  esac
}

set_target() {
  if [[ -n "$target_dir" ]]; then
    echo "error: target was specified more than once" >&2
    exit 1
  fi
  target_dir="$(expand_path "$1")"
}

parse_args() {
  while [[ $# -gt 0 ]]; do
    case "$1" in
      install|push)
        mode="install"
        shift
        ;;
      pull|sync-back|reverse)
        mode="pull"
        shift
        ;;
      --target)
        [[ $# -ge 2 ]] || { echo "error: --target requires a value" >&2; exit 1; }
        set_target "$2"
        shift 2
        ;;
      --codex)
        codex_mode=1
        shift
        ;;
      --list)
        list_only=1
        shift
        ;;
      --delete)
        delete_extra=1
        shift
        ;;
      --dry-run)
        dry_run=1
        shift
        ;;
      -h|--help)
        usage
        exit 0
        ;;
      -*)
        echo "error: unknown option '$1'" >&2
        usage >&2
        exit 1
        ;;
      *)
        set_target "$1"
        shift
        ;;
    esac
  done

  if [[ "$list_only" -eq 1 ]]; then
    return 0
  fi

  if [[ -z "$target_dir" ]]; then
    echo "error: target directory is required" >&2
    usage >&2
    exit 1
  fi
}

resolve_github_dir() {
  local target="$1"
  if [[ "$(basename "$target")" == ".github" ]]; then
    printf '%s\n' "$target"
  else
    printf '%s/.github\n' "$target"
  fi
}

check_target() {
  local target="$1"
  local github_dir="$2"
  local target_root

  if [[ "$(basename "$target")" == ".github" ]]; then
    target_root="$(dirname "$target")"
  else
    target_root="$target"
  fi

  if [[ ! -d "$target_root" ]]; then
    echo "error: target root does not exist: $target_root" >&2
    exit 1
  fi

  if [[ "$mode" == "pull" && ! -d "$github_dir" ]]; then
    echo "error: source .github directory does not exist: $github_dir" >&2
    exit 1
  fi
}

resolve_target_root() {
  local target="$1"
  if [[ "$(basename "$target")" == ".github" ]]; then
    dirname "$target"
  else
    printf '%s\n' "$target"
  fi
}

frontmatter_value() {
  local key="$1"
  local file="$2"
  local value

  value="$(awk -v key="$key" '
    NR == 1 && $0 == "---" { in_frontmatter = 1; next }
    in_frontmatter && $0 == "---" { exit }
    in_frontmatter && index($0, key ":") == 1 {
      value = substr($0, length(key) + 2)
      sub(/^[[:space:]]+/, "", value)
      print value
      exit
    }
  ' "$file")"

  value="${value#\"}"
  value="${value%\"}"
  value="${value#\'}"
  value="${value%\'}"
  printf '%s\n' "$value"
}

list_assets() {
  local item
  local name
  local description

  printf 'Skills:\n'
  for item in "$repo_root"/skills/*/SKILL.md; do
    [[ -f "$item" ]] || continue
    name="$(frontmatter_value name "$item")"
    description="$(frontmatter_value description "$item")"
    [[ -n "$name" ]] || name="$(basename "$(dirname "$item")")"
    printf '  %-24s %s\n' "$name" "$description"
  done

  printf '\nRole agents:\n'
  for item in "$repo_root"/agents/*.agent.md; do
    [[ -f "$item" ]] || continue
    name="$(basename "$item" .agent.md)"
    description="$(frontmatter_value description "$item")"
    printf '  %-24s %s\n' "$name" "$description"
  done
}

rsync_args() {
  local allow_delete="${1:-1}"
  local args=(
    -a
    --copy-links
    --exclude ".git/"
    --exclude "*.so"
    --exclude "*.pyc"
    --exclude "__pycache__/"
  )

  if [[ "$delete_extra" -eq 1 && "$allow_delete" -eq 1 ]]; then
    args+=(--delete)
  fi

  if [[ "$dry_run" -eq 1 ]]; then
    args+=(--dry-run --itemize-changes)
  fi

  printf '%s\n' "${args[@]}"
}

copy_dir() {
  local category="$1"
  local src="$2"
  local dst="$3"
  local allow_delete="${4:-1}"
  local args=()

  if [[ ! -d "$src" ]]; then
    if [[ "$mode" == "pull" ]]; then
      printf 'skip: %s does not exist\n' "$src"
      return 0
    fi

    echo "error: source directory does not exist: $src" >&2
    exit 1
  fi

  mkdir -p "$dst"
  while IFS= read -r arg; do
    args+=("$arg")
  done < <(rsync_args "$allow_delete")

  rsync "${args[@]}" "$src/" "$dst/"
  printf '%s: %s -> %s\n' "$category" "$src" "$dst"
}

copy_file() {
  local label="$1"
  local src="$2"
  local dst="$3"
  local args=()

  if [[ ! -f "$src" ]]; then
    if [[ "$mode" == "pull" ]]; then
      printf 'skip: %s does not exist\n' "$src"
      return 0
    fi

    echo "error: source file does not exist: $src" >&2
    exit 1
  fi

  mkdir -p "$(dirname "$dst")"
  while IFS= read -r arg; do
    args+=("$arg")
  done < <(rsync_args)

  rsync "${args[@]}" "$src" "$dst"
  printf '%s: %s -> %s\n' "$label" "$src" "$dst"
}

sync_category() {
  local category="$1"
  local github_dir="$2"
  local src
  local dst

  if [[ "$mode" == "install" ]]; then
    src="$repo_root/$category"
    dst="$github_dir/$category"
  else
    src="$github_dir/$category"
    dst="$repo_root/$category"
  fi

  copy_dir "$category" "$src" "$dst"
}

sync_context() {
  local target_root="$1"
  local src
  local dst

  if [[ "$mode" == "install" ]]; then
    src="$repo_root/CONTEXT.md"
    dst="$target_root/CONTEXT.md"
  else
    src="$target_root/CONTEXT.md"
    dst="$repo_root/CONTEXT.md"
  fi

  copy_file CONTEXT.md "$src" "$dst"
}

sync_codex_assets() {
  local target_root="$1"
  local agents_dst="$target_root/AGENTS.md"

  if [[ "$codex_mode" -ne 1 ]]; then
    return 0
  fi

  if [[ "$mode" != "install" ]]; then
    printf 'skip: Codex root assets are install-only; pull still uses .github assets as the source of truth\n'
    return 0
  fi

  if [[ -e "$agents_dst" ]]; then
    copy_file AGENTS.template.md "$repo_root/AGENTS.template.md" "$target_root/AGENTS.l2-agent-hub.md"
    printf 'skip: %s already exists; merge AGENTS.l2-agent-hub.md manually if needed\n' "$agents_dst"
  else
    copy_file AGENTS.md "$repo_root/AGENTS.template.md" "$agents_dst"
  fi

  copy_dir "codex skills" "$repo_root/skills" "$target_root/skills" 0
}

pylibfst_installed() {
  python3 - <<'PY' >/dev/null 2>&1
import importlib.util
raise SystemExit(0 if importlib.util.find_spec("pylibfst") else 1)
PY
}

maybe_install_pylibfst() {
  if [[ "$mode" != "install" || "$dry_run" -eq 1 ]]; then
    return 0
  fi

  if pylibfst_installed; then
    return 0
  fi

  printf 'pylibfst is not installed in the current python3 environment.\n' >&2
  printf 'Install it now with `python3 -m pip install pylibfst`? [y/N] ' >&2

  local answer
  if ! read -r answer; then
    printf '\nskip: pylibfst was not installed\n' >&2
    return 0
  fi

  case "$answer" in
    y|Y|yes|YES)
      python3 -m pip install pylibfst
      ;;
    *)
      printf 'skip: pylibfst was not installed\n' >&2
      ;;
  esac
}

main() {
  parse_args "$@"

  if [[ "$list_only" -eq 1 ]]; then
    list_assets
    exit 0
  fi

  command -v rsync >/dev/null || {
    echo "error: rsync is required" >&2
    exit 1
  }

  local github_dir
  local target_root
  github_dir="$(resolve_github_dir "$target_dir")"
  target_root="$(resolve_target_root "$target_dir")"
  check_target "$target_dir" "$github_dir"
  maybe_install_pylibfst

  if [[ "$mode" == "install" ]]; then
    mkdir -p "$github_dir"
  fi

  sync_category agents "$github_dir"
  sync_category prompts "$github_dir"
  sync_category skills "$github_dir"
  sync_context "$target_root"
  sync_codex_assets "$target_root"

  if [[ "$dry_run" -eq 1 ]]; then
    printf '\ncompleted dry run: %s\n' "$mode"
  else
    printf '\ncompleted: %s\n' "$mode"
  fi
}

main "$@"
