#!/usr/bin/env bash
# EXPERIMENTAL: start one Claude Code session that uses the local llama-server
# (Anthropic-compatible Messages API) instead of Anthropic's models.
# Settings apply to this session only; your normal `claude` is unchanged.
# Expect slow first turns: Claude Code sends very large prompts.
# See docs/06-serving-and-clients.md section 6.5.

set -euo pipefail

ENV_FILE="${TRASHCAN_ENV:-$HOME/.config/trashcan/env}"
# shellcheck disable=SC1090
source "$ENV_FILE"

export ANTHROPIC_BASE_URL="$TRASHCAN_HOST"
export ANTHROPIC_AUTH_TOKEN="$TRASHCAN_API_KEY"
export ANTHROPIC_MODEL="${TRASHCAN_AGENT_MODEL:-code}"
export ANTHROPIC_DEFAULT_HAIKU_MODEL="fast"

exec claude "$@"
