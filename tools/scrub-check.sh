#!/usr/bin/env bash
# Publication gate: grep every file in the repo for things that must never be published.
# Skips the scrubbers themselves (capture.py, results.py) and the site tests (they hold fake leaks on purpose).
# Prints each hit as file:line:match and exits 1 if there is any. Run before every commit/push.
cd "$(dirname "$0")/.." || exit 2
fail=0
check() {  # label, extended regex
  local hits
  hits=$(grep -rEnI --exclude-dir=.git --exclude=scrub-check.sh --exclude=capture.py --exclude=results.py --exclude=scrub.py --exclude-dir=tests --exclude-dir=.venv -e "$2" . 2>/dev/null)
  if [ -n "$hits" ]; then
    echo "== $1"; echo "$hits" | cut -c1-200; fail=1
  else
    echo "ok  $1"
  fi
}
check "JWTs"                     'eyJ[A-Za-z0-9_-]{16,}'
check "login poll URL"           'cli-login\?code='
check "GitHub tokens"            'gh[pousr]_[A-Za-z0-9]{20,}|github_pat_[A-Za-z0-9_]{20,}'
check "API keys"                 '\b(sk|gsk|rk)[-_][A-Za-z0-9_-]{16,}|AKIA[A-Z0-9]{16}|c2a-support-[A-Za-z0-9]{16,}'
check "email addresses"          '[A-Za-z0-9._%+-]+@[A-Za-z0-9-]+\.[A-Za-z]{2,}'
check "AWS account IDs"          '(^|[^0-9.])[0-9]{12}([^0-9.]|$)'
check "account-id prefixes"      '(^|[^0-9])[0-9]{13}-'
check "ARNs"                     'arn:aws'
check "ECR registries"           'dkr\.ecr\.'
check "connection strings"       '(postgres(ql)?|mysql|mongodb|redis)://[^<[:space:]]'
check "passwords"                '(password|passwd)["'"'"']?[[:space:]]*[:=][[:space:]]*["'"'"'][^"'"'"'<$]'
check "internal hosts"           '\.control\.apps\.clue2\.app|llm-gateway\.|\.svc\.cluster\.local|coordinator\.|\.rds\.amazonaws\.com'
check "private IPs"              '(^|[^0-9.])(10\.[0-9]+\.[0-9]+\.[0-9]+|192\.168\.[0-9]+\.[0-9]+|172\.(1[6-9]|2[0-9]|3[01])\.[0-9]+\.[0-9]+)'
check "project UUIDs"            '[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}'
check "local paths"              '/Users/|/var/folders/'
check "platform internals"       'kpack|[Pp]aketo|ksvc|[Kk]native|service-binding Secret|C2A_SYSTEM_ENV|showrun-samples'
exit $fail
