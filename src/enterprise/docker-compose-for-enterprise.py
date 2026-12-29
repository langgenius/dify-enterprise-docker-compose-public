import os
import re
from pathlib import Path

from modifier import TextModifier

docker_compose_for_enterprise_file_path = "docker/docker-compose.yaml"

VERSION = os.environ.get("VERSION")


def update_api_worker_shared_env():
    """
    Inject enterprise env_file entry into each shared config anchor.
    CE 1.20 uses separate shared config anchors and env_file references.
    Entry is inserted before `- ./.env` so user .env still wins.
    """
    anchors = [
        r"^x-shared-api-config: &shared-api-config$",
        r"^\s*x-shared-worker-config:\s*&shared-worker-config\s*$",
        r"^x-knowledge-fs-celery-worker: &knowledge-fs-celery-worker$",
        r"^\s*x-shared-worker-beat-config:\s*&shared-worker-beat-config\s*$",
    ]
    for anchor_pattern in anchors:
        modifier = TextModifier().open(docker_compose_for_enterprise_file_path)
        modifier.searchNextLineByRegex(anchor_pattern).searchNextLineByRegex(
            r"^\s*-\s*\./.env\s*$"
        ).up(1).appendLineAfter(
            "- path: ./envs/enterprise/shared.env", indent=4
        ).appendLineAfter(
            "  required: true", indent=4
        ).save()
    print("- Shared anchor env_file entries injected successfully!")


def update_plugin_daemon_shared_env():
    """
    Inject enterprise env_file entry into the plugin_daemon service.
    plugin_daemon isn't built on a shared x-* anchor like api/worker/worker-beat,
    so it needs its own injection point. Entry is inserted before `- ./.env`
    so user .env still wins.
    """
    modifier = TextModifier().open(docker_compose_for_enterprise_file_path)
    modifier.searchNextLineByRegex(r"^\s*plugin_daemon:\s*$").searchNextLineByRegex(
        r"^\s*-\s*\./.env\s*$"
    ).up(1).appendLineAfter(
        "- path: ./envs/enterprise/plugin-daemon.env", indent=6
    ).appendLineAfter(
        "  required: true", indent=6
    ).save()
    print("- plugin_daemon env_file entry injected successfully!")


def update_web_hitl():
    modifier = TextModifier().open(docker_compose_for_enterprise_file_path)
    modifier.searchNextLineByRegex(r"^  web:$").appendLineAfter(
        "environment:", indent=4
    ).appendLineAfter('NEXT_PUBLIC_ENABLE_HITL_IM: "false"', indent=6).save()
    print("- New HITL disabled for Enterprise web")


def add_evaluation_worker():
    modifier = TextModifier().open(docker_compose_for_enterprise_file_path)
    modifier.searchNextLineByRegex(r"^  worker:$").replaceBy(
        "worker: &enterprise-worker", auto_indent=True
    ).searchNextLineByRegex(r"^networks:$").up(1).appendBatchLinesAfter(
        """  # Evaluation runs in a dedicated prefork worker.
  worker_evaluation:
    <<: *enterprise-worker
    environment:
      MODE: worker
      MIGRATION_ENABLED: "false"
      CELERY_WORKER_QUEUES: evaluation
      CELERY_WORKER_POOL: prefork
      CELERY_WORKER_CONCURRENCY: ${EVALUATION_WORKER_CONCURRENCY:-2}

"""
    ).save()
    print("- Dedicated evaluation worker added successfully!")


def update_db_section():
    """
    db_postgres:
      volumes:
        - ./dify-postgresql-init.sql:/docker-entrypoint-initdb.d/dify-postgresql-init.sql

    db_mysql:
      volumes:
        - ./dify-mysql-init.sql:/docker-entrypoint-initdb.d/dify-mysql-init.sql

    Keeps the 'profiles' section on both db services (community behavior preserved).
    The active database is selected via DB_TYPE / COMPOSE_PROFILES.
    """
    # Step 1: Add the enterprise init SQL file to db_postgres volumes
    modifier = TextModifier().open(docker_compose_for_enterprise_file_path)

    modifier.searchNextLineByRegex(r"^\s{2}db_postgres:\s*$").searchNextLineByRegex(
        r"^\s*volumes:\s*$"
    ).appendLineAfter(
        "- ./dify-postgresql-init.sql:/docker-entrypoint-initdb.d/dify-postgresql-init.sql",
        indent=6,
    ).save()

    print("- 'db_postgres:' volumes updated successfully!")

    # Step 2: Add the enterprise init SQL file to db_mysql volumes
    modifier = TextModifier().open(docker_compose_for_enterprise_file_path)

    modifier.searchNextLineByRegex(r"^\s{2}db_mysql:\s*$").searchNextLineByRegex(
        r"^\s*volumes:\s*$"
    ).appendLineAfter(
        "- ./dify-mysql-init.sql:/docker-entrypoint-initdb.d/dify-mysql-init.sql",
        indent=6,
    ).save()

    print("- 'db_mysql:' volumes updated successfully!")


def add_enterprise_services():
    services_to_add = f"""  dify-enterprise:
    image: langgenius/dify-ee-enterprise:{VERSION}
    restart: always
    user: root
    ports:
      - "8082:8082"
      - "9000:9000"
    env_file:
      - path: ./envs/enterprise/core.env
        required: true
      - path: ./envs/enterprise/db.env
        required: true
      - path: ./envs/enterprise/redis.env
        required: true
      - path: ./envs/enterprise/enterprise.env
        required: true
      - path: ./.env
        required: false
    environment:
      # Community DB vars (not in enterprise env_file)
      DB_HOST: ${{DB_HOST:-db_postgres}}
      DB_PORT: ${{DB_PORT:-5432}}
      # Compat: fall back to community DB_USERNAME/DB_PASSWORD if DB_USER/DB_PASS not set
      DB_USER: ${{DB_USER:-${{DB_USERNAME:-postgres}}}}
      DB_PASS: ${{DB_PASS:-${{DB_PASSWORD:-difyai123456}}}}
      # Community vars renamed for enterprise service
      DIFY_SECRET_KEY: ${{SECRET_KEY:-dify123456}}
      DIFY_CONSOLE_WEB_URL: ${{CONSOLE_WEB_URL:-http://console.dify.local}}
      DIFY_CONSOLE_API_URL: ${{CONSOLE_API_URL:-http://console.dify.local}}
      DIFY_WEBAPP_URL: ${{APP_WEB_URL:-http://app.dify.local}}
      DIFY_WEBAPP_API_URL: ${{APP_API_URL:-http://app.dify.local}}
      DIFY_INNER_API_KEY: ${{INNER_API_KEY:-difyai123456}}
      # Community Redis vars (not in enterprise env_file)
      REDIS_HOST: ${{REDIS_HOST:-redis}}
      REDIS_PORT: ${{REDIS_PORT:-6379}}
      REDIS_USERNAME: ${{REDIS_USERNAME:-}}
      REDIS_PASSWORD: ${{REDIS_PASSWORD:-difyai123456}}
      REDIS_DB: ${{REDIS_DB:-0}}
      REDIS_USE_SSL: ${{REDIS_USE_SSL:-false}}
      REDIS_SENTINEL_SERVICE_NAME: ${{REDIS_SENTINEL_SERVICE_NAME:-}}
      REDIS_SENTINEL_USERNAME: ${{REDIS_SENTINEL_USERNAME:-}}
      REDIS_SENTINEL_PASSWORD: ${{REDIS_SENTINEL_PASSWORD:-}}
      # Go OTel — renames ENTERPRISE_GO_OTEL_* → standard OTEL_* names
      OTEL_SDK_DISABLED: ${{ENTERPRISE_GO_OTEL_SDK_DISABLED:-true}}
      OTEL_EXPORTER_OTLP_ENDPOINT: ${{ENTERPRISE_GO_OTEL_EXPORTER_OTLP_ENDPOINT:-}}
      OTEL_EXPORTER_OTLP_PROTOCOL: ${{ENTERPRISE_GO_OTEL_EXPORTER_OTLP_PROTOCOL:-grpc}}
      OTEL_EXPORTER_OTLP_HEADERS: ${{ENTERPRISE_GO_OTEL_EXPORTER_OTLP_HEADERS:-}}
      OTEL_TRACES_EXPORTER: ${{ENTERPRISE_GO_OTEL_TRACES_EXPORTER:-otlp}}
      OTEL_METRICS_EXPORTER: ${{ENTERPRISE_GO_OTEL_METRICS_EXPORTER:-otlp}}
      OTEL_TRACES_SAMPLER: ${{ENTERPRISE_GO_OTEL_TRACES_SAMPLER:-parentbased_traceidratio}}
      OTEL_TRACES_SAMPLER_ARG: ${{ENTERPRISE_GO_OTEL_TRACES_SAMPLER_ARG:-0.1}}
      OTEL_RESOURCE_ATTRIBUTES: ${{ENTERPRISE_GO_OTEL_RESOURCE_ATTRIBUTES:-}}
      # ENTERPRISE_LICENSE_SERVER: ${{ENTERPRISE_LICENSE_SERVER:-https://licenses.dify.ai/server}}
      # ENTERPRISE_LICENSE_MODE: ${{ENTERPRISE_LICENSE_MODE:-online}}
    depends_on:
      db_postgres:
        condition: service_healthy
        required: false
      db_mysql:
        condition: service_healthy
        required: false
      redis:
        condition: service_healthy

  dify-enterprise-frontend:
    image: langgenius/dify-ee-enterprise-frontend:{VERSION}
    restart: always
    deploy:
      replicas: 1
    environment:
      API_URL: ${{ENTERPRISE_URL:-http://enterprise.dify.local}}
      AUDIT_LOG_MAX_SEARCH_INTERVAL: ${{OSS_MIGRATION_DELAY_DAYS:-90}}
      RELEASE_VERSION: "{VERSION} (Docker)"
      MARKETPLACE_API_URL: ${{MARKETPLACE_API_URL:-https://marketplace.dify.ai}}
      MARKETPLACE_ENABLED: ${{MARKETPLACE_ENABLED:-true}}
"""
    modifier = TextModifier().open(docker_compose_for_enterprise_file_path)

    modifier.searchNextLineByRegex(r"^\s*services:\s*$").appendLineAfter(
        "# Dify Enterprise Service", indent=2
    ).appendBatchLinesAfter(services_to_add, noTailNewline=False).save()

    print(
        "- 'dify-enterprise' and 'dify-enterprise-frontend' services added successfully!"
    )


def update_sandbox_python_path():
    """
    Pin sandbox PYTHON_PATH so a stale python_path in a user's already-mounted
    volumes/sandbox/conf/config.yaml can't override the image default on upgrade.
    CE 1.20 moved PIP_MIRROR_URL into envs/core-services/sandbox.defaults, so
    the pin is injected as an environment block at the service head.
    """
    modifier = TextModifier().open(docker_compose_for_enterprise_file_path)

    modifier.searchNextLineByRegex(r"^\s*sandbox:\s*$").appendLineAfter(
        "environment:", indent=4
    ).appendLineAfter(
        "# Pinned explicitly so upgrades aren't broken by a stale python_path in a",
        indent=6,
    ).appendLineAfter(
        "# user's mounted volumes/sandbox/conf/config.yaml from an older image.",
        indent=6,
    ).appendLineAfter(
        "PYTHON_PATH: ${SANDBOX_PYTHON_PATH:-/opt/python/bin/python3}", indent=6
    ).save()

    print("- 'sandbox' PYTHON_PATH pinned successfully!")


def update_unstructured_section():
    """
    unstructured:
      image: downloads.unstructured.io/unstructured-io/unstructured-api:0.1.16
    """
    modifier = TextModifier().open(docker_compose_for_enterprise_file_path)

    new_image_version = (
        "downloads.unstructured.io/unstructured-io/unstructured-api:0.1.16"
    )

    modifier.searchNextLineByRegex(r"^\s*unstructured:\s*$").searchNextLineByRegex(
        r"^\s*image:.+$"
    ).replaceBy(f"image: {new_image_version}", auto_indent=True).save()

    print("- 'unstructured' node updated successfully!")


def update_gateway_section():
    service_to_add = f"""  dify-gateway:
    image: langgenius/dify-ee-gateway:{VERSION}
    ports:
      - "80:3080"
      - "443:3443"
    restart: always
    env_file:
      - path: ./envs/enterprise/gateway.env
        required: true
      - path: ./.env
        required: false
    environment:
      # Community routing vars (resolved from host .env at parse time)
      MQ_REDIS_DSN: ${{MQ_REDIS_DSN:-redis://:${{REDIS_PASSWORD:-difyai123456}}@redis:6379}}
      CONSOLE_API_URL: ${{CONSOLE_API_URL:-console.dify.local}}
      ENTERPRISE_URL: ${{ENTERPRISE_URL:-enterprise.dify.local}}
      APP_API_URL: ${{APP_API_URL:-app.dify.local}}
      FILES_URL: ${{FILES_URL:-upload.dify.local}}
      API_URL: ${{API_URL:-api.dify.local}}
      ALLOW_ORIGINS: ${{ALLOW_ORIGINS:-http://localhost:3000,http://localhost:3001,http://localhost:5001,http://localhost:3002}}
    volumes:
      - ./gateway_configs:/seed:ro
    entrypoint: ["/bin/sh", "-c", "mkdir -p /app/gateway_configs && cp -a /seed/. /app/gateway_configs/ && cd /app && exec /bin/sh /app/gateway_configs/gateway_entrypoint.sh"]
"""
    modifier = TextModifier().open(docker_compose_for_enterprise_file_path)
    modifier.searchNextLineByRegex(r"^\s*services:\s*$").appendLineAfter(
        "# Dify Gateway Service", indent=2
    ).appendBatchLinesAfter(service_to_add, noTailNewline=False).save()

    # Enterprise gateway replaces the bundled nginx/Certbot frontend.
    path = Path(docker_compose_for_enterprise_file_path)
    compose, removed = re.subn(
        r"(?ms)^(?:  # [^\n]*\n)*  (?:certbot|nginx):\n.*?"
        r"(?=^  (?:#|[\w-]+:)|^\S|\Z)",
        "",
        path.read_text(encoding="utf-8"),
    )
    if removed != 2:
        raise ValueError("Expected to replace both community certbot and nginx services")
    path.write_text(compose, encoding="utf-8")

    print("- 'dify-gateway' service added successfully!")


def update_audit_section():
    """
    dify-audit:
      image: langgenius/dify-ee-audit:{VERSION}
    """
    service_to_add = f"""  dify-audit:
    image: langgenius/dify-ee-audit:{VERSION}
    ports:
      - "8083:8083"
    restart: always
    env_file:
      - path: ./envs/enterprise/core.env
        required: true
      - path: ./envs/enterprise/db.env
        required: true
      - path: ./envs/enterprise/redis.env
        required: true
      - path: ./envs/enterprise/audit.env
        required: true
      - path: ./.env
        required: false
    environment:
      # Community DB vars (not in enterprise env_file)
      DB_HOST: ${{DB_HOST:-db_postgres}}
      DB_PORT: ${{DB_PORT:-5432}}
      # Compat: fall back to community DB_USERNAME/DB_PASSWORD if DB_USER/DB_PASS not set
      DB_USER: ${{DB_USER:-${{DB_USERNAME:-postgres}}}}
      DB_PASS: ${{DB_PASS:-${{DB_PASSWORD:-difyai123456}}}}
      # OSS — renames AUDIT_* prefix to service var names
      STORAGE_TYPE: ${{AUDIT_STORAGE_TYPE:-local}}
      STORAGE_BUCKET_NAME: ${{AUDIT_STORAGE_BUCKET_NAME:-}}
      STORAGE_LOCAL_PATH: ${{AUDIT_STORAGE_LOCAL_PATH:-./data}}
      S3_USE_AWS_MANAGED_IAM: ${{AUDIT_S3_USE_AWS_MANAGED_IAM:-false}}
      S3_ENDPOINT: ${{AUDIT_S3_ENDPOINT:-}}
      S3_REGION: ${{AUDIT_S3_REGION:-}}
      S3_ACCESS_KEY: ${{AUDIT_S3_ACCESS_KEY:-}}
      S3_SECRET_KEY: ${{AUDIT_S3_SECRET_KEY:-}}
      S3_USE_PATH_STYLE: ${{AUDIT_S3_USE_PATH_STYLE:-false}}
      USE_AWS_S3: ${{AUDIT_USE_AWS_S3:-false}}
      AZURE_BLOB_ACCOUNT_NAME: ${{AUDIT_AZURE_BLOB_ACCOUNT_NAME:-}}
      AZURE_BLOB_ACCOUNT_KEY: ${{AUDIT_AZURE_BLOB_ACCOUNT_KEY:-}}
      AZURE_BLOB_CONTAINER_NAME: ${{AUDIT_AZURE_BLOB_CONTAINER_NAME:-}}
      AZURE_BLOB_ACCOUNT_URL: ${{AUDIT_AZURE_BLOB_ACCOUNT_URL:-}}
      AZURE_BLOB_STORAGE_CONTAINER_NAME: ${{AUDIT_AZURE_BLOB_STORAGE_CONTAINER_NAME:-}}
      AZURE_BLOB_STORAGE_CONNECTION_STRING: ${{AUDIT_AZURE_BLOB_STORAGE_CONNECTION_STRING:-}}
      ALIYUN_OSS_ACCESS_KEY: ${{AUDIT_ALIYUN_OSS_ACCESS_KEY:-}}
      ALIYUN_OSS_SECRET_KEY: ${{AUDIT_ALIYUN_OSS_SECRET_KEY:-}}
      ALIYUN_OSS_ENDPOINT: ${{AUDIT_ALIYUN_OSS_ENDPOINT:-}}
      ALIYUN_OSS_REGION: ${{AUDIT_ALIYUN_OSS_REGION:-}}
      ALIYUN_OSS_AUTH_VERSION: ${{AUDIT_ALIYUN_OSS_AUTH_VERSION:-}}
      ALIYUN_OSS_PATH: ${{AUDIT_ALIYUN_OSS_PATH:-}}
      GOOGLE_STORAGE_SERVICE_ACCOUNT_JSON_BASE64: ${{AUDIT_GOOGLE_STORAGE_SERVICE_ACCOUNT_JSON_BASE64:-}}
      GCS_CREDENTIALS: ${{AUDIT_GCS_CREDENTIALS:-}}
      TENCENT_COS_SECRET_ID: ${{AUDIT_TENCENT_COS_SECRET_ID:-}}
      TENCENT_COS_SECRET_KEY: ${{AUDIT_TENCENT_COS_SECRET_KEY:-}}
      TENCENT_COS_REGION: ${{AUDIT_TENCENT_COS_REGION:-}}
      TENCENT_COS_SCHEME: ${{AUDIT_TENCENT_COS_SCHEME:-http}}
      HUAWEI_OBS_ACCESS_KEY: ${{AUDIT_HUAWEI_OBS_ACCESS_KEY:-}}
      HUAWEI_OBS_SECRET_KEY: ${{AUDIT_HUAWEI_OBS_SECRET_KEY:-}}
      HUAWEI_OBS_SERVER: ${{AUDIT_HUAWEI_OBS_SERVER:-}}
      VOLCENGINE_TOS_SECRET_KEY: ${{AUDIT_VOLCENGINE_TOS_SECRET_KEY:-}}
      VOLCENGINE_TOS_ACCESS_KEY: ${{AUDIT_VOLCENGINE_TOS_ACCESS_KEY:-}}
      VOLCENGINE_TOS_ENDPOINT: ${{AUDIT_VOLCENGINE_TOS_ENDPOINT:-}}
      VOLCENGINE_TOS_REGION: ${{AUDIT_VOLCENGINE_TOS_REGION:-}}
      # Community Redis vars (not in enterprise env_file)
      REDIS_HOST: ${{REDIS_HOST:-redis}}
      REDIS_PORT: ${{REDIS_PORT:-6379}}
      REDIS_USERNAME: ${{REDIS_USERNAME:-}}
      REDIS_PASSWORD: ${{REDIS_PASSWORD:-difyai123456}}
      REDIS_DB: ${{REDIS_DB:-0}}
      REDIS_USE_SSL: ${{REDIS_USE_SSL:-false}}
      REDIS_SENTINEL_SERVICE_NAME: ${{REDIS_SENTINEL_SERVICE_NAME:-}}
      REDIS_SENTINEL_USERNAME: ${{REDIS_SENTINEL_USERNAME:-}}
      REDIS_SENTINEL_PASSWORD: ${{REDIS_SENTINEL_PASSWORD:-}}
      # Enterprise collector auth (matches dify-enterprise-collector API_KEY)
      DIFY_INNER_API_KEY: ${{INNER_API_KEY:-difyai123456}}
    depends_on:
      db_postgres:
        condition: service_healthy
        required: false
      db_mysql:
        condition: service_healthy
        required: false
      redis:
        condition: service_healthy
"""
    modifier = TextModifier().open(docker_compose_for_enterprise_file_path)
    modifier.searchNextLineByRegex(r"^\s*services:\s*$").appendLineAfter(
        "# Dify Audit Service", indent=2
    ).appendBatchLinesAfter(service_to_add, noTailNewline=False).save()

    print("- 'dify-audit' service added successfully!")


def add_plugin_manager_service():
    service_to_add = f"""  dify-plugin-manager:
    image: langgenius/dify-ee-plugin-manager:{VERSION}
    ports:
      - "8084:8084"
      - "9084:9084"
    restart: always
    env_file:
      - path: ./envs/enterprise/core.env
        required: true
      - path: ./envs/enterprise/db.env
        required: true
      - path: ./envs/enterprise/redis.env
        required: true
      - path: ./envs/enterprise/plugin-manager.env
        required: true
      - path: ./.env
        required: false
    environment:
      # Community DB vars (not in enterprise env_file)
      DB_HOST: ${{DB_HOST:-db_postgres}}
      DB_PORT: ${{DB_PORT:-5432}}
      # Compat: fall back to community DB_USERNAME/DB_PASSWORD if DB_USER/DB_PASS not set
      DB_USER: ${{DB_USER:-${{DB_USERNAME:-postgres}}}}
      DB_PASS: ${{DB_PASS:-${{DB_PASSWORD:-difyai123456}}}}
      # Community Redis vars (not in enterprise env_file)
      REDIS_HOST: ${{REDIS_HOST:-redis}}
      REDIS_PORT: ${{REDIS_PORT:-6379}}
      REDIS_USERNAME: ${{REDIS_USERNAME:-}}
      REDIS_PASSWORD: ${{REDIS_PASSWORD:-difyai123456}}
      REDIS_DB: ${{REDIS_DB:-0}}
      REDIS_USE_SSL: ${{REDIS_USE_SSL:-false}}
      REDIS_SENTINEL_SERVICE_NAME: ${{REDIS_SENTINEL_SERVICE_NAME:-}}
      REDIS_SENTINEL_USERNAME: ${{REDIS_SENTINEL_USERNAME:-}}
      REDIS_SENTINEL_PASSWORD: ${{REDIS_SENTINEL_PASSWORD:-}}
      # Rename ENTERPRISE_API_SECRET_KEY → ENTERPRISE_API_KEY for plugin-manager
      ENTERPRISE_API_KEY: ${{ENTERPRISE_API_SECRET_KEY:-difyai123456}}
      # Follow the daemon's key so changing PLUGIN_DAEMON_KEY in .env updates both sides
      DAEMON_CLIENT_SERVER_KEY: ${{PLUGIN_DAEMON_KEY:-lYkiYYT6owG+71oLerGzA7GXCgOT++6ovaezWAjpCjf+Sjc3ZtU+qUEi}}
    depends_on:
      db_postgres:
        condition: service_healthy
        required: false
      db_mysql:
        condition: service_healthy
        required: false
      redis:
        condition: service_healthy
"""
    modifier = TextModifier().open(docker_compose_for_enterprise_file_path)
    modifier.searchNextLineByRegex(r"^\s*services:\s*$").appendLineAfter(
        "# Dify Plugin Manager Service", indent=2
    ).appendBatchLinesAfter(service_to_add, noTailNewline=False).save()

    print("- 'dify-plugin-manager' service added successfully!")


def update_enterprise_collector_section():
    service_to_add = f"""  dify-enterprise-collector:
    image: langgenius/dify-ee-collector:{VERSION}
    restart: always
    env_file:
      - path: ./envs/enterprise/db.env
        required: true
      - path: ./.env
        required: false
    environment:
      # Used to decrypt headers from endpoint config
      SECRET_KEY: ${{SECRET_KEY:-difyai123456}}
      REDIS_DSN: ${{REDIS_DSN:-redis://:${{REDIS_PASSWORD:-difyai123456}}@redis:6379}}
      DB_HOST: ${{DB_HOST:-db_postgres}}
      DB_PORT: ${{DB_PORT:-5432}}
      # Compat: fall back to community DB_USERNAME/DB_PASSWORD if DB_USER/DB_PASS not set
      DB_USER: ${{DB_USER:-${{DB_USERNAME:-postgres}}}}
      DB_PASS: ${{DB_PASS:-${{DB_PASSWORD:-difyai123456}}}}
      API_KEY: ${{INNER_API_KEY:-difyai123456}}
    depends_on:
      db_postgres:
        condition: service_healthy
        required: false
      db_mysql:
        condition: service_healthy
        required: false
      redis:
        condition: service_healthy
"""
    modifier = TextModifier().open(docker_compose_for_enterprise_file_path)
    modifier.searchNextLineByRegex(r"^\s*services:\s*$").appendLineAfter(
        "# Dify Enterprise Collector Service", indent=2
    ).appendBatchLinesAfter(service_to_add, noTailNewline=False).save()
    print("- 'dify-enterprise-collector' service added successfully!")


def add_enterprise_rbac_service():
    service_to_add = f"""  dify-enterprise-rbac:
    image: langgenius/dify-ee-rbac:{VERSION}
    restart: always
    ports:
      - "8086:8086"
    env_file:
      - path: ./envs/enterprise/core.env
        required: true
      - path: ./envs/enterprise/db.env
        required: true
      - path: ./envs/enterprise/rbac.env
        required: true
      - path: ./.env
        required: false
    environment:
      # Community DB vars (host/port shared with community services)
      DB_HOST: ${{DB_HOST:-db_postgres}}
      DB_PORT: ${{DB_PORT:-5432}}
    depends_on:
      db_postgres:
        condition: service_healthy
        required: false
      db_mysql:
        condition: service_healthy
        required: false
      redis:
        condition: service_healthy
"""
    modifier = TextModifier().open(docker_compose_for_enterprise_file_path)
    modifier.searchNextLineByRegex(r"^\s*services:\s*$").appendLineAfter(
        "# Dify Enterprise RBAC Service", indent=2
    ).appendBatchLinesAfter(service_to_add, noTailNewline=False).save()
    print("- 'dify-enterprise-rbac' service added successfully!")


def update_sandbox_image(file_path):
    """
    Update sandbox service image to enterprise naming (tag = VERSION).
    """
    if not VERSION:
        print(
            f"Warning: VERSION not set, skipping sandbox image update in {file_path}"
        )
        return

    modifier = TextModifier().open(file_path)

    modifier.searchNextLineByRegex(r"^\s*sandbox:\s*$").searchNextLineByRegex(
        r"^\s*image:\s*langgenius/dify-sandbox:.*$"
    ).replaceBy(
        f"image: langgenius/dify-ee-sandbox:{VERSION}", auto_indent=True
    ).save()

    print(f"- 'sandbox' image updated to dify-ee-sandbox:{VERSION} in {file_path}")


def update_plugin_daemon_image(file_path):
    """
    Update plugin_daemon service image to enterprise local variant (tag = VERSION).
    """
    if not VERSION:
        print(
            f"Warning: VERSION not set, skipping plugin_daemon image update in {file_path}"
        )
        return

    modifier = TextModifier().open(file_path)

    modifier.searchNextLineByRegex(r"^\s*plugin_daemon:\s*$").searchNextLineByRegex(
        r"^\s*image:\s*langgenius/dify-plugin-daemon:.*$"
    ).replaceBy(
        f"image: langgenius/dify-ee-plugin-daemon-local:{VERSION}",
        auto_indent=True,
    ).save()

    print(
        f"- 'plugin_daemon' image updated to dify-ee-plugin-daemon-local:{VERSION} in {file_path}"
    )


def update_agent_backend_image(file_path):
    """
    Update agent_backend service image to enterprise naming (tag = VERSION).
    Mirrors dify-helm's agentBackend.image.repository (langgenius/dify-ee-agent-backend).
    """
    if not VERSION:
        print(
            f"Warning: VERSION not set, skipping agent_backend image update in {file_path}"
        )
        return

    try:
        modifier = TextModifier().open(file_path)
        modifier.searchNextLineByRegex(r"^  agent_backend:\s*$").searchNextLineByRegex(
            r"^\s*image:\s*langgenius/dify-agent-backend:.*$"
        ).replaceBy(
            f"image: langgenius/dify-ee-agent-backend:{VERSION}", auto_indent=True
        ).save()

        print(
            f"- 'agent_backend' image updated to dify-ee-agent-backend:{VERSION} in {file_path}"
        )
    except Exception:
        print(f"- 'agent_backend' not found in {file_path}, skipping")


def update_local_sandbox_image(file_path):
    """
    Update local_sandbox service image to the enterprise agent-runtime build (tag = VERSION).
    local_sandbox is docker-compose's counterpart to dify-helm's agentRuntime fallback
    (no sandboxGateway/CRD concept in compose) — same shellctl image, enterprise naming
    is langgenius/dify-ee-agent-runtime per agentRuntime.image.repository.
    """
    if not VERSION:
        print(
            f"Warning: VERSION not set, skipping local_sandbox image update in {file_path}"
        )
        return

    try:
        modifier = TextModifier().open(file_path)
        modifier.searchNextLineByRegex(r"^\s*local_sandbox:\s*$").searchNextLineByRegex(
            r"^\s*image:\s*langgenius/dify-agent-local-sandbox:.*$"
        ).replaceBy(
            f"image: langgenius/dify-ee-agent-runtime:{VERSION}", auto_indent=True
        ).save()

        print(
            f"- 'local_sandbox' image updated to dify-ee-agent-runtime:{VERSION} in {file_path}"
        )
    except Exception:
        print(f"- 'local_sandbox' not found in {file_path}, skipping")


def update_api_image(file_path):
    """
    Update api service image version
    """
    if not VERSION:
        print(f"Warning: VERSION not set, skipping api image update in {file_path}")
        return

    modifier = TextModifier().open(file_path)

    modifier.searchNextLineByRegex(r"^  api:\s*$").searchNextLineByRegex(
        r"^\s*image:\s*langgenius/dify-api:.*$"
    ).replaceBy(f"image: langgenius/dify-ee-api:{VERSION}", auto_indent=True).save()

    print(f"- 'api' image updated to dify-ee-api:{VERSION} in {file_path}")


def update_worker_image(file_path):
    """
    Update worker service image version
    """
    if not VERSION:
        print(
            f"Warning: VERSION not set, skipping worker image update in {file_path}"
        )
        return

    modifier = TextModifier().open(file_path)

    modifier.searchNextLineByRegex(r"^\s*worker:\s*$").searchNextLineByRegex(
        r"^\s*image:\s*langgenius/dify-api:.*$"
    ).replaceBy(f"image: langgenius/dify-ee-api:{VERSION}", auto_indent=True).save()

    print(f"- 'worker' image updated to dify-ee-api:{VERSION} in {file_path}")


def update_worker_beat_image(file_path):
    """
    Update worker_beat service image version
    """
    if not VERSION:
        print(
            f"Warning: VERSION not set, skipping worker_beat image update in {file_path}"
        )
        return

    modifier = TextModifier().open(file_path)

    modifier.searchNextLineByRegex(r"^\s*worker_beat:\s*$").searchNextLineByRegex(
        r"^\s*image:\s*langgenius/dify-api:.*$"
    ).replaceBy(f"image: langgenius/dify-ee-api:{VERSION}", auto_indent=True).save()

    print(f"- 'worker_beat' image updated to dify-ee-api:{VERSION} in {file_path}")


def update_web_image(file_path):
    """
    Update web service image version
    """
    if not VERSION:
        print(f"Warning: VERSION not set, skipping web image update in {file_path}")
        return

    modifier = TextModifier().open(file_path)

    modifier.searchNextLineByRegex(r"^\s*web:\s*$").searchNextLineByRegex(
        r"^\s*image:\s*langgenius/dify-web:.*$"
    ).replaceBy(f"image: langgenius/dify-ee-web:{VERSION}", auto_indent=True).save()

    print(f"- 'web' image updated to dify-ee-web:{VERSION} in {file_path}")


def update_api_websocket_image(file_path):
    """
    Update api_websocket service image version (collaboration profile, CE 1.14.1+)
    """
    if not VERSION:
        print(f"Warning: VERSION not set, skipping api_websocket image update in {file_path}")
        return

    if not os.path.exists(file_path):
        return

    modifier = TextModifier().open(file_path)

    try:
        modifier.searchNextLineByRegex(r"^\s*api_websocket:\s*$").searchNextLineByRegex(
            r"^\s*image:\s*langgenius/dify-api:.*$"
        ).replaceBy(f"image: langgenius/dify-ee-api:{VERSION}", auto_indent=True).save()
        print(f"- 'api_websocket' image updated to dify-ee-api:{VERSION} in {file_path}")
    except Exception:
        print(f"- 'api_websocket' not found in {file_path}, skipping")


def update_community_docker_compose_files():
    """
    Update all community docker-compose files with version variables
    Includes: docker-compose.yaml, docker-compose-template.yaml, and docker-compose.middleware.yaml
    """
    docker_compose_files = [
        "docker/docker-compose.yaml",
        "docker/docker-compose-template.yaml",  # Template file included for api/worker/beat/web updates
        "docker/docker-compose.middleware.yaml",
    ]

    for file_path in docker_compose_files:
        if not os.path.exists(file_path):
            print(f"Warning: File {file_path} does not exist, skipping...")
            continue

        # Update api, worker, worker_beat, web, sandbox, plugin_daemon (all tag = VERSION)
        update_api_image(file_path)
        update_worker_image(file_path)
        update_worker_beat_image(file_path)
        update_web_image(file_path)
        update_sandbox_image(file_path)
        update_plugin_daemon_image(file_path)
        update_api_websocket_image(file_path)
        update_agent_backend_image(file_path)
        update_local_sandbox_image(file_path)

        # The KnowledgeFS upgrade worker uses the standard API image (no bundled
        # engine required), so it follows the enterprise API image. Optional
        # knowledge_fs_*_worker services keep upstream KNOWLEDGE_FS_WORKER_IMAGE
        # wiring: the published EE API image does not bundle that engine.
        if file_path == docker_compose_for_enterprise_file_path:
            modifier = TextModifier().open(file_path)
            modifier.searchNextLineByRegex(
                r"^  worker_knowledge_fs_upgrade:$"
            ).searchNextLineByRegex(r"^    image: langgenius/dify-api:.*$").replaceBy(
                f"image: langgenius/dify-ee-api:{VERSION}", auto_indent=True
            ).save()


if __name__ == "__main__":
    if not VERSION:
        raise RuntimeError(
            "VERSION is required (set in .versions and passed by make build)"
        )
    print(
        "------------------------------------------------------------------------"
    )
    print("Generating docker-compose.yaml for Dify Enterprise...")

    update_api_worker_shared_env()
    update_plugin_daemon_shared_env()
    update_db_section()
    add_enterprise_services()
    update_unstructured_section()
    update_gateway_section()
    update_audit_section()
    add_plugin_manager_service()
    update_enterprise_collector_section()
    add_enterprise_rbac_service()
    update_sandbox_python_path()

    print("Docker-compose.yaml for Dify Enterprise generated successfully!")
    print(
        "------------------------------------------------------------------------"
    )

    print("Updating community docker-compose files with version variables...")
    update_community_docker_compose_files()
    print("Community docker-compose files updated successfully!")

    update_web_hitl()
    add_evaluation_worker()
