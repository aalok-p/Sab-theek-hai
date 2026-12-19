#!/usr/bin/env bash
# Point the Telegram bot at the HTTP API webhook, with the secret token header.
#
#   ./scripts/set_webhook.sh <api-url>
#
# Token and secret come from the environment or from SSM Parameter Store:
#   /sth/telegram_token   (SecureString)
#   /sth/telegram_secret  (SecureString)
# Region is AWS_REGION or ap-south-1.
set -euo pipefail

API_URL="${1:-}"
if [[ -z "$API_URL" ]]; then
  echo "usage: $0 <api-url>   e.g. https://abc123.execute-api.ap-south-1.amazonaws.com/prod" >&2
  exit 1
fi

REGION="${AWS_REGION:-ap-south-1}"

if [[ -z "${TG_TOKEN:-}" ]]; then
  TG_TOKEN="$(aws ssm get-parameter --name /sth/telegram_token --with-decryption \
    --query 'Parameter.Value' --output text --region "$REGION")"
fi
if [[ -z "${TG_SECRET:-}" ]]; then
  TG_SECRET="$(aws ssm get-parameter --name /sth/telegram_secret --with-decryption \
    --query 'Parameter.Value' --output text --region "$REGION")"
fi

WEBHOOK_URL="${API_URL%/}/telegram"

curl -fsS -X POST "https://api.telegram.org/bot${TG_TOKEN}/setWebhook" \
  -H 'Content-Type: application/json' \
  -d "$(printf '{"url":"%s","secret_token":"%s","allowed_updates":["message","callback_query"]}' "$WEBHOOK_URL" "$TG_SECRET")"
echo
curl -fsS "https://api.telegram.org/bot${TG_TOKEN}/getWebhookInfo"
echo
