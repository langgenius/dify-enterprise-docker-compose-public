#!/bin/sh
set -eu

# Function to trim http:// or https:// from a domain
trim_url_prefix() {
    domain=$1
    domain=${domain#http://}
    domain=${domain#https://}
    domain=${domain%/}
    printf '%s\n' "$domain"
}

generate_redis_dsn() {
    protocol="redis"
    if [ "${REDIS_USE_SSL:-false}" = "true" ]; then
        protocol="rediss"
    fi

    auth_part=""
    if [ -n "${REDIS_USERNAME:-}" ]; then
        auth_part="${REDIS_USERNAME}:"
    fi
    if [ -n "${REDIS_PASSWORD:-}" ]; then
        auth_part="${auth_part}${REDIS_PASSWORD}"
    fi
    if [ -n "${auth_part}" ]; then
        auth_part="${auth_part}@"
    fi

    printf "%s://%s%s:%s/%s" \
        "${protocol}" \
        "${auth_part}" \
        "${REDIS_HOST:-redis}" \
        "${REDIS_PORT:-6379}" \
        "${REDIS_DB:-0}"
}

to_lower() {
    printf '%s' "${1:-}" | tr '[:upper:]' '[:lower:]'
}

is_falsy() {
    case "$(to_lower "${1:-}")" in
        0|false|no|n|off) return 0 ;;
        *) return 1 ;;
    esac
}

# Set default values for environment variables
export MQ_REDIS_DSN=${MQ_REDIS_DSN:-$(generate_redis_dsn)}
export CADDY_CONSOLE_DOMAIN=${CONSOLE_API_URL:-"console.dify.local"}
export CADDY_ENTERPRISE_DOMAIN=${ENTERPRISE_URL:-${ENTERPRISE_API_URL:-"enterprise.dify.local"}}
export CADDY_APP_DOMAIN=${APP_API_URL:-"app.dify.local"}
export CADDY_FILE_DOMAIN=${FILES_URL:-"upload.dify.local"}
export CADDY_API_DOMAIN=${API_URL:-"api.dify.local"}
export CADDY_TRIGGER_DOMAIN=${TRIGGER_API_URL:-"trigger.dify.local"}

# Socket.IO upstream for workflow collaboration. The dedicated api_websocket
# service (collaboration compose profile, on by default) is the only upstream
# that runs a websocket-capable gunicorn worker; api:5001 uses plain gevent and
# cannot serve the upgrade. Set GATEWAY_SOCKET_IO_UPSTREAM to override.
export CADDY_SOCKETIO_UPSTREAM=${GATEWAY_SOCKET_IO_UPSTREAM:-api_websocket:5001}

export GATEWAY_TRANSPORT_DIAL_TIMEOUT=${GATEWAY_TRANSPORT_DIAL_TIMEOUT:-30s}
export GATEWAY_TRANSPORT_KEEPALIVE=${GATEWAY_TRANSPORT_KEEPALIVE:-30s}
export GATEWAY_TRANSPORT_KEEPALIVE_INTERVAL=${GATEWAY_TRANSPORT_KEEPALIVE_INTERVAL:-30s}

# Trim URL prefixes from domain variables
export CADDY_CONSOLE_DOMAIN=$(trim_url_prefix "$CADDY_CONSOLE_DOMAIN")
export CADDY_ENTERPRISE_DOMAIN=$(trim_url_prefix "$CADDY_ENTERPRISE_DOMAIN")
export CADDY_APP_DOMAIN=$(trim_url_prefix "$CADDY_APP_DOMAIN")
export CADDY_FILE_DOMAIN=$(trim_url_prefix "$CADDY_FILE_DOMAIN")
export CADDY_API_DOMAIN=$(trim_url_prefix "$CADDY_API_DOMAIN")
export CADDY_TRIGGER_DOMAIN=$(trim_url_prefix "$CADDY_TRIGGER_DOMAIN")

# Gateway TLS mode switch (default keeps the current http-only behavior)
# - off:      HTTP only (auto_https off)
# - auto:     Automatic HTTPS via ACME/Let's Encrypt (requires public DNS + ports 80/443 reachable)
# - internal: Self-signed internal CA (for LAN/no-public-DNS)
# - custom:   Use custom cert/key files (mounted into container)
GATEWAY_TLS_MODE="${GATEWAY_TLS_MODE:-off}"
GATEWAY_AUTO_HTTPS_REDIRECT="${GATEWAY_AUTO_HTTPS_REDIRECT:-true}"
GATEWAY_HTTP_PORT="${GATEWAY_HTTP_PORT:-3080}"
GATEWAY_HTTPS_PORT="${GATEWAY_HTTPS_PORT:-3443}"
GATEWAY_ACME_EMAIL="${GATEWAY_ACME_EMAIL:-}"
GATEWAY_TLS_CERT_FILE="${GATEWAY_TLS_CERT_FILE:-/etc/ssl/caddy/fullchain.pem}"
GATEWAY_TLS_KEY_FILE="${GATEWAY_TLS_KEY_FILE:-/etc/ssl/caddy/privkey.pem}"

export CADDY_HTTP_PORT="${GATEWAY_HTTP_PORT}"
export CADDY_HTTPS_PORT="${GATEWAY_HTTPS_PORT}"
export CADDY_EMAIL_LINE=""
export CADDY_AUTO_HTTPS_LINE=""
export CADDY_TLS_DIRECTIVE=""
export CADDY_CONSOLE_SITE_ADDR=""
export CADDY_ENTERPRISE_SITE_ADDR=""
export CADDY_APP_SITE_ADDR=""
export CADDY_FILE_SITE_ADDR=""
export CADDY_API_SITE_ADDR=""
export CADDY_TRIGGER_SITE_ADDR=""
export HTTP_REDIRECT_BLOCKS=""

# Derive Caddy TLS behavior and site addresses based on the TLS mode.
if [ -n "${GATEWAY_ACME_EMAIL}" ]; then
    export CADDY_EMAIL_LINE="email ${GATEWAY_ACME_EMAIL}"
fi

gateway_tls_mode="$(to_lower "${GATEWAY_TLS_MODE}")"
case "${gateway_tls_mode}" in
    off|http)
        export CADDY_AUTO_HTTPS_LINE="auto_https off"
        export CADDY_TLS_DIRECTIVE=""
        export CADDY_CONSOLE_SITE_ADDR="http://${CADDY_CONSOLE_DOMAIN}:${CADDY_HTTP_PORT}"
        export CADDY_ENTERPRISE_SITE_ADDR="http://${CADDY_ENTERPRISE_DOMAIN}:${CADDY_HTTP_PORT}"
        export CADDY_APP_SITE_ADDR="http://${CADDY_APP_DOMAIN}:${CADDY_HTTP_PORT}"
        export CADDY_FILE_SITE_ADDR="http://${CADDY_FILE_DOMAIN}:${CADDY_HTTP_PORT}"
        export CADDY_API_SITE_ADDR="http://${CADDY_API_DOMAIN}:${CADDY_HTTP_PORT}"
        export CADDY_TRIGGER_SITE_ADDR="http://${CADDY_TRIGGER_DOMAIN}:${CADDY_HTTP_PORT}"
        ;;
    auto|acme|letsencrypt)
        export CADDY_AUTO_HTTPS_LINE="auto_https disable_redirects"
        export CADDY_TLS_DIRECTIVE=""
        export CADDY_CONSOLE_SITE_ADDR="https://${CADDY_CONSOLE_DOMAIN}:${CADDY_HTTPS_PORT}"
        export CADDY_ENTERPRISE_SITE_ADDR="https://${CADDY_ENTERPRISE_DOMAIN}:${CADDY_HTTPS_PORT}"
        export CADDY_APP_SITE_ADDR="https://${CADDY_APP_DOMAIN}:${CADDY_HTTPS_PORT}"
        export CADDY_FILE_SITE_ADDR="https://${CADDY_FILE_DOMAIN}:${CADDY_HTTPS_PORT}"
        export CADDY_API_SITE_ADDR="https://${CADDY_API_DOMAIN}:${CADDY_HTTPS_PORT}"
        export CADDY_TRIGGER_SITE_ADDR="https://${CADDY_TRIGGER_DOMAIN}:${CADDY_HTTPS_PORT}"
        ;;
    internal|internalca)
        export CADDY_AUTO_HTTPS_LINE="auto_https off"
        export CADDY_TLS_DIRECTIVE="tls internal"
        export CADDY_CONSOLE_SITE_ADDR="https://${CADDY_CONSOLE_DOMAIN}:${CADDY_HTTPS_PORT}"
        export CADDY_ENTERPRISE_SITE_ADDR="https://${CADDY_ENTERPRISE_DOMAIN}:${CADDY_HTTPS_PORT}"
        export CADDY_APP_SITE_ADDR="https://${CADDY_APP_DOMAIN}:${CADDY_HTTPS_PORT}"
        export CADDY_FILE_SITE_ADDR="https://${CADDY_FILE_DOMAIN}:${CADDY_HTTPS_PORT}"
        export CADDY_API_SITE_ADDR="https://${CADDY_API_DOMAIN}:${CADDY_HTTPS_PORT}"
        export CADDY_TRIGGER_SITE_ADDR="https://${CADDY_TRIGGER_DOMAIN}:${CADDY_HTTPS_PORT}"
        ;;
    custom|manual)
        export CADDY_AUTO_HTTPS_LINE="auto_https off"
        export CADDY_TLS_DIRECTIVE="tls ${GATEWAY_TLS_CERT_FILE} ${GATEWAY_TLS_KEY_FILE}"
        export CADDY_CONSOLE_SITE_ADDR="https://${CADDY_CONSOLE_DOMAIN}:${CADDY_HTTPS_PORT}"
        export CADDY_ENTERPRISE_SITE_ADDR="https://${CADDY_ENTERPRISE_DOMAIN}:${CADDY_HTTPS_PORT}"
        export CADDY_APP_SITE_ADDR="https://${CADDY_APP_DOMAIN}:${CADDY_HTTPS_PORT}"
        export CADDY_FILE_SITE_ADDR="https://${CADDY_FILE_DOMAIN}:${CADDY_HTTPS_PORT}"
        export CADDY_API_SITE_ADDR="https://${CADDY_API_DOMAIN}:${CADDY_HTTPS_PORT}"
        export CADDY_TRIGGER_SITE_ADDR="https://${CADDY_TRIGGER_DOMAIN}:${CADDY_HTTPS_PORT}"
        ;;
    *)
        echo "Error: unknown GATEWAY_TLS_MODE='${GATEWAY_TLS_MODE}'. Use one of: off|auto|internal|custom" >&2
        exit 1
        ;;
esac

# Optional HTTP->HTTPS redirect blocks for HTTPS modes.
if [ "${gateway_tls_mode}" != "off" ] && [ "${gateway_tls_mode}" != "http" ] && ! is_falsy "${GATEWAY_AUTO_HTTPS_REDIRECT}"; then
    HTTP_REDIRECT_BLOCKS="http://${CADDY_CONSOLE_DOMAIN}:${CADDY_HTTP_PORT} {\\n\\tredir https://${CADDY_CONSOLE_DOMAIN}{uri} permanent\\n}\\n\\n"
    HTTP_REDIRECT_BLOCKS="${HTTP_REDIRECT_BLOCKS}http://${CADDY_ENTERPRISE_DOMAIN}:${CADDY_HTTP_PORT} {\\n\\tredir https://${CADDY_ENTERPRISE_DOMAIN}{uri} permanent\\n}\\n\\n"
    HTTP_REDIRECT_BLOCKS="${HTTP_REDIRECT_BLOCKS}http://${CADDY_APP_DOMAIN}:${CADDY_HTTP_PORT} {\\n\\tredir https://${CADDY_APP_DOMAIN}{uri} permanent\\n}\\n\\n"
    HTTP_REDIRECT_BLOCKS="${HTTP_REDIRECT_BLOCKS}http://${CADDY_FILE_DOMAIN}:${CADDY_HTTP_PORT} {\\n\\tredir https://${CADDY_FILE_DOMAIN}{uri} permanent\\n}\\n\\n"
    HTTP_REDIRECT_BLOCKS="${HTTP_REDIRECT_BLOCKS}http://${CADDY_API_DOMAIN}:${CADDY_HTTP_PORT} {\\n\\tredir https://${CADDY_API_DOMAIN}{uri} permanent\\n}\\n\\n"
    HTTP_REDIRECT_BLOCKS="${HTTP_REDIRECT_BLOCKS}http://${CADDY_TRIGGER_DOMAIN}:${CADDY_HTTP_PORT} {\\n\\tredir https://${CADDY_TRIGGER_DOMAIN}{uri} permanent\\n}\\n"
    export HTTP_REDIRECT_BLOCKS
fi

# Build allowed origins list with http:// and https:// variants
# Always include default domains, append user-defined origins if provided
DOMAINS="${CADDY_CONSOLE_DOMAIN} ${CADDY_ENTERPRISE_DOMAIN} ${CADDY_APP_DOMAIN} ${CADDY_FILE_DOMAIN} ${CADDY_API_DOMAIN} ${CADDY_TRIGGER_DOMAIN}"
DEFAULT_ORIGINS=""
for domain in $DOMAINS; do
    DEFAULT_ORIGINS="${DEFAULT_ORIGINS}http://${domain} https://${domain} "
done

if [ -z "${ALLOW_ORIGINS:-}" ]; then
    ALLOW_ORIGINS="$DEFAULT_ORIGINS"
else
    ALLOW_ORIGINS="${DEFAULT_ORIGINS}${ALLOW_ORIGINS}"
fi
# Support both comma-separated and space-separated ALLOW_ORIGINS inputs.
ALLOW_ORIGINS="$(echo "${ALLOW_ORIGINS}" | tr ',' ' ' | tr -s ' ' | sed 's/^ *//; s/ *$//')"

# Generate Caddy matcher lines from ALLOW_ORIGINS
CORS_MATCHER_LINES=""
for origin in $ALLOW_ORIGINS; do
    CORS_MATCHER_LINES="${CORS_MATCHER_LINES}\t\theader Origin ${origin}\n"
done
export CORS_MATCHER_LINES

if [ ! -f "./gateway_configs/Caddyfile.template" ]; then
    echo "Error: Caddyfile.template not found!" >&2
    exit 1
fi

# Process template and inject CORS matcher lines
TEMP_CADDYFILE="$(mktemp)"
trap 'rm -f "$TEMP_CADDYFILE"' EXIT

if command -v envsubst >/dev/null 2>&1; then
    envsubst < ./gateway_configs/Caddyfile.template > "$TEMP_CADDYFILE"
else
    echo "Using awk for template processing (envsubst not available)"
    awk \
        -v MQ_REDIS_DSN="$MQ_REDIS_DSN" \
        -v CADDY_CONSOLE_SITE_ADDR="$CADDY_CONSOLE_SITE_ADDR" \
        -v CADDY_ENTERPRISE_SITE_ADDR="$CADDY_ENTERPRISE_SITE_ADDR" \
        -v CADDY_APP_SITE_ADDR="$CADDY_APP_SITE_ADDR" \
        -v CADDY_FILE_SITE_ADDR="$CADDY_FILE_SITE_ADDR" \
        -v CADDY_API_SITE_ADDR="$CADDY_API_SITE_ADDR" \
        -v CADDY_TRIGGER_SITE_ADDR="$CADDY_TRIGGER_SITE_ADDR" \
        -v CADDY_HTTP_PORT="$CADDY_HTTP_PORT" \
        -v CADDY_HTTPS_PORT="$CADDY_HTTPS_PORT" \
        -v CADDY_EMAIL_LINE="$CADDY_EMAIL_LINE" \
        -v CADDY_AUTO_HTTPS_LINE="$CADDY_AUTO_HTTPS_LINE" \
        -v CADDY_TLS_DIRECTIVE="$CADDY_TLS_DIRECTIVE" \
        -v CADDY_SOCKETIO_UPSTREAM="$CADDY_SOCKETIO_UPSTREAM" \
        -v GATEWAY_TRANSPORT_DIAL_TIMEOUT="$GATEWAY_TRANSPORT_DIAL_TIMEOUT" \
        -v GATEWAY_TRANSPORT_KEEPALIVE="$GATEWAY_TRANSPORT_KEEPALIVE" \
        -v GATEWAY_TRANSPORT_KEEPALIVE_INTERVAL="$GATEWAY_TRANSPORT_KEEPALIVE_INTERVAL" \
        '{
            gsub(/\$\{MQ_REDIS_DSN\}/, MQ_REDIS_DSN);
            gsub(/\$\{CADDY_CONSOLE_SITE_ADDR\}/, CADDY_CONSOLE_SITE_ADDR);
            gsub(/\$\{CADDY_ENTERPRISE_SITE_ADDR\}/, CADDY_ENTERPRISE_SITE_ADDR);
            gsub(/\$\{CADDY_APP_SITE_ADDR\}/, CADDY_APP_SITE_ADDR);
            gsub(/\$\{CADDY_FILE_SITE_ADDR\}/, CADDY_FILE_SITE_ADDR);
            gsub(/\$\{CADDY_API_SITE_ADDR\}/, CADDY_API_SITE_ADDR);
            gsub(/\$\{CADDY_TRIGGER_SITE_ADDR\}/, CADDY_TRIGGER_SITE_ADDR);
            gsub(/\$\{CADDY_HTTP_PORT\}/, CADDY_HTTP_PORT);
            gsub(/\$\{CADDY_HTTPS_PORT\}/, CADDY_HTTPS_PORT);
            gsub(/\$\{CADDY_EMAIL_LINE\}/, CADDY_EMAIL_LINE);
            gsub(/\$\{CADDY_AUTO_HTTPS_LINE\}/, CADDY_AUTO_HTTPS_LINE);
            gsub(/\$\{CADDY_TLS_DIRECTIVE\}/, CADDY_TLS_DIRECTIVE);
            gsub(/\$\{CADDY_SOCKETIO_UPSTREAM\}/, CADDY_SOCKETIO_UPSTREAM);
            gsub(/\$\{GATEWAY_TRANSPORT_DIAL_TIMEOUT\}/, GATEWAY_TRANSPORT_DIAL_TIMEOUT);
            gsub(/\$\{GATEWAY_TRANSPORT_KEEPALIVE\}/, GATEWAY_TRANSPORT_KEEPALIVE);
            gsub(/\$\{GATEWAY_TRANSPORT_KEEPALIVE_INTERVAL\}/, GATEWAY_TRANSPORT_KEEPALIVE_INTERVAL);
            print;
        }' \
        ./gateway_configs/Caddyfile.template > "$TEMP_CADDYFILE"
fi

awk -v cors_repl="$CORS_MATCHER_LINES" -v redir_repl="$HTTP_REDIRECT_BLOCKS" '
    BEGIN {
        gsub(/\\t/, "\t", cors_repl);
        gsub(/\\n/, "\n", cors_repl);
        gsub(/\\t/, "\t", redir_repl);
        gsub(/\\n/, "\n", redir_repl);
    }
    {
        gsub(/\{\{CORS_MATCHER_LINES\}\}/, cors_repl);
        gsub(/\{\{HTTP_REDIRECT_BLOCKS\}\}/, redir_repl);
        print;
    }
' "$TEMP_CADDYFILE" > ./gateway_configs/Caddyfile
rm -f "$TEMP_CADDYFILE"
trap - EXIT

# Verify the generated Caddyfile
if [ ! -s "./gateway_configs/Caddyfile" ]; then
    echo "Error: Generated Caddyfile is empty!" >&2
    exit 1
fi

# Run the gateway with the generated config
exec ./gateway run --config ./gateway_configs/Caddyfile
