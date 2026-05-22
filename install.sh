#!/usr/bin/env bash
set -euo pipefail

DEFAULT_REPO="Ivyfeather/l2-agent-hub"
DEFAULT_REF="main"

repo="$DEFAULT_REPO"
ref="$DEFAULT_REF"
source_dir=""
list_only=0

declare -a selected_skills=()
declare -a target_dirs=()

usage() {
  cat <<'EOF'
Install skills from a l2-agent-hub style repository.

Usage:
  ./install.sh [options]
  curl -fsSL https://raw.githubusercontent.com/Ivyfeather/l2-agent-hub/main/install.sh | bash

Options:
  --list                 List available skills and exit
  --skill NAME           Install one skill; repeat for multiple skills
  --all                  Install all skills (default when no --skill is given)
  --agent codex          Install into ~/.codex/skills
  --agent agents         Install into ~/.agents/skills
  --agent all            Install into both ~/.codex/skills and ~/.agents/skills
  --dir PATH             Install into a custom skill directory; repeatable
  --repo OWNER/REPO      GitHub repository to clone from
  --ref REF              Branch, tag, or commit-ish to install
  --source PATH          Install from an existing local checkout instead of GitHub
  -h, --help             Show this help text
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

add_target_dir() {
  local dir
  dir="$(expand_path "$1")"
  for existing in "${target_dirs[@]:-}"; do
    if [[ "$existing" == "$dir" ]]; then
      return 0
    fi
  done
  target_dirs+=("$dir")
}

parse_description() {
  local skill_file="$1"
  awk '
    NR == 1 && $0 == "---" { in_frontmatter = 1; next }
    in_frontmatter && $0 == "---" { exit }
    in_frontmatter && $0 ~ /^description:[[:space:]]*/ {
      sub(/^description:[[:space:]]*/, "", $0)
      gsub(/^["'"'"']|["'"'"']$/, "", $0)
      print
      exit
    }
  ' "$skill_file"
}

list_skills() {
  local skills_root="$1"
  local skill_dir skill_name description

  find "$skills_root" -mindepth 1 -maxdepth 1 -type d | sort | while read -r skill_dir; do
    skill_name="$(basename "$skill_dir")"
    description=""
    if [[ -f "$skill_dir/SKILL.md" ]]; then
      description="$(parse_description "$skill_dir/SKILL.md")"
    fi

    if [[ -n "$description" ]]; then
      printf '%-24s %s\n' "$skill_name" "$description"
    else
      printf '%s\n' "$skill_name"
    fi
  done
}

backup_existing() {
  local dst="$1"
  if [[ ! -e "$dst" && ! -L "$dst" ]]; then
    return 0
  fi

  local backup="${dst}.bak.$(date +%Y%m%d%H%M%S)"
  mv "$dst" "$backup"
  printf 'backed up: %s -> %s\n' "$dst" "$backup"
}

install_skill() {
  local src="$1"
  local dst_root="$2"
  local skill_name
  skill_name="$(basename "$src")"

  mkdir -p "$dst_root"
  backup_existing "$dst_root/$skill_name"
  cp -R "$src" "$dst_root/$skill_name"
  printf 'installed: %s -> %s\n' "$skill_name" "$dst_root/$skill_name"
}

while [[ $# -gt 0 ]]; do
  case "$1" in
    --list)
      list_only=1
      shift
      ;;
    --skill)
      [[ $# -ge 2 ]] || { echo "error: --skill requires a value" >&2; exit 1; }
      selected_skills+=("$2")
      shift 2
      ;;
    --all)
      shift
      ;;
    --agent)
      [[ $# -ge 2 ]] || { echo "error: --agent requires a value" >&2; exit 1; }
      case "$2" in
        codex) add_target_dir "~/.codex/skills" ;;
        agents) add_target_dir "~/.agents/skills" ;;
        all)
          add_target_dir "~/.codex/skills"
          add_target_dir "~/.agents/skills"
          ;;
        *)
          echo "error: unsupported agent '$2' (expected codex, agents, or all)" >&2
          exit 1
          ;;
      esac
      shift 2
      ;;
    --dir)
      [[ $# -ge 2 ]] || { echo "error: --dir requires a value" >&2; exit 1; }
      add_target_dir "$2"
      shift 2
      ;;
    --repo)
      [[ $# -ge 2 ]] || { echo "error: --repo requires a value" >&2; exit 1; }
      repo="$2"
      shift 2
      ;;
    --ref)
      [[ $# -ge 2 ]] || { echo "error: --ref requires a value" >&2; exit 1; }
      ref="$2"
      shift 2
      ;;
    --source)
      [[ $# -ge 2 ]] || { echo "error: --source requires a value" >&2; exit 1; }
      source_dir="$(expand_path "$2")"
      shift 2
      ;;
    -h|--help)
      usage
      exit 0
      ;;
    *)
      echo "error: unknown argument '$1'" >&2
      usage >&2
      exit 1
      ;;
  esac
done

if [[ ${#target_dirs[@]} -eq 0 && $list_only -eq 0 ]]; then
  add_target_dir "~/.codex/skills"
fi

repo_root=""
temp_dir=""

cleanup() {
  if [[ -n "$temp_dir" && -d "$temp_dir" ]]; then
    rm -rf "$temp_dir"
  fi
}
trap cleanup EXIT

if [[ -n "$source_dir" ]]; then
  repo_root="$source_dir"
  if [[ ! -d "$repo_root/skills" ]]; then
    echo "error: '$repo_root' does not contain a skills/ directory" >&2
    exit 1
  fi
else
  temp_dir="$(mktemp -d)"
  repo_root="$temp_dir/repo"
  git clone \
    --depth 1 \
    --filter=blob:none \
    --sparse \
    --branch "$ref" \
    "https://github.com/$repo.git" \
    "$repo_root" >/dev/null
  git -C "$repo_root" sparse-checkout set skills >/dev/null
fi

skills_root="$repo_root/skills"

if [[ $list_only -eq 1 ]]; then
  list_skills "$skills_root"
  exit 0
fi

if [[ ${#selected_skills[@]} -eq 0 ]]; then
  while read -r skill_dir; do
    selected_skills+=("$(basename "$skill_dir")")
  done < <(find "$skills_root" -mindepth 1 -maxdepth 1 -type d | sort)
fi

for skill_name in "${selected_skills[@]}"; do
  if [[ ! -d "$skills_root/$skill_name" ]]; then
    echo "error: skill '$skill_name' was not found in $repo" >&2
    echo >&2
    echo "available skills:" >&2
    list_skills "$skills_root" >&2
    exit 1
  fi
done

for target_dir in "${target_dirs[@]}"; do
  for skill_name in "${selected_skills[@]}"; do
    install_skill "$skills_root/$skill_name" "$target_dir"
  done
done

printf '\ncompleted: installed %s skill(s)\n' "${#selected_skills[@]}"
