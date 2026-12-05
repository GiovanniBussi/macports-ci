#!/bin/bash
set -euo pipefail

fail() {
  printf 'macports-ci action: %s\n' "$*" >&2
  exit 1
}

[[ "$RUNNER_OS" == macOS ]] || fail 'a macOS runner is required'
case "$MACPORTS_CI_COMMAND" in
  install|localports|ccache) ;;
  *) fail 'command must be install, localports, or ccache' ;;
esac
for value in "$MACPORTS_CI_SOURCE" "$MACPORTS_CI_REMOVE_BREW" "$MACPORTS_CI_CCACHE_SAVE"; do
  case "$value" in
    true|false) ;;
    *) fail 'source, remove-brew, and ccache-save must be true or false' ;;
  esac
done
case "$MACPORTS_CI_SYNC" in
  rsync|tarball|github) ;;
  *) fail 'sync must be rsync, tarball, or github' ;;
esac
[[ -z "$MACPORTS_CI_VERSION" || "$MACPORTS_CI_VERSION" =~ ^[0-9]+\.[0-9]+\.[0-9]+$ ]] ||
  fail 'version must have the form X.Y.Z'
[[ "$MACPORTS_CI_PREFIX" == /* && "$MACPORTS_CI_PREFIX" != *$'\n'* && "$MACPORTS_CI_PREFIX" != *$'\r'* ]] ||
  fail 'prefix must be an absolute path without line breaks'

cd "$GITHUB_WORKSPACE"
if [[ -n "$MACPORTS_CI_LOCAL_PORTS" ]]; then
  [[ -d "$MACPORTS_CI_LOCAL_PORTS" ]] || fail 'local-ports must name an existing directory'
elif [[ "$MACPORTS_CI_COMMAND" == localports ]]; then
  fail 'local-ports is required for command localports'
fi

case "$MACPORTS_CI_COMMAND" in
  install)
    args=(install "--prefix=$MACPORTS_CI_PREFIX" "--sync=$MACPORTS_CI_SYNC")
    [[ -z "$MACPORTS_CI_VERSION" ]] || args+=("--version=$MACPORTS_CI_VERSION")
    if [[ "$MACPORTS_CI_SOURCE" == true ]]; then args+=(--source); fi
    if [[ "$MACPORTS_CI_REMOVE_BREW" == true ]]; then args+=(--remove-brew); fi
    # Source so an optional localports call below sees the installed port.
    source "$MACPORTS_CI_ACTION_PATH/macports-ci" "${args[@]}"
    if [[ -n "$MACPORTS_CI_LOCAL_PORTS" ]]; then
      source "$MACPORTS_CI_ACTION_PATH/macports-ci" localports "$MACPORTS_CI_LOCAL_PORTS"
    fi
    ;;
  localports)
    source "$MACPORTS_CI_ACTION_PATH/macports-ci" localports "$MACPORTS_CI_LOCAL_PORTS"
    ;;
  ccache)
    args=(ccache)
    if [[ "$MACPORTS_CI_CCACHE_SAVE" == true ]]; then args+=(--save); fi
    source "$MACPORTS_CI_ACTION_PATH/macports-ci" "${args[@]}"
    ;;
esac
