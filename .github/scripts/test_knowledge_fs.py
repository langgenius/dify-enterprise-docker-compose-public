"""Render the generated Enterprise bundle with Docker Compose. No daemon is needed."""

import json
import os
import shutil
import subprocess
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
OVERLAY = "docker-compose.knowledge-fs.yaml"


def check_bundle(stage):
    # Run the real generator in an empty directory, away from deployed envs and volumes.
    for name in ("src", "doc", ".versions", "Makefile"):
        (stage / name).symlink_to(ROOT / name)
    env = {name: os.environ[name] for name in ("PATH", "HOME")}
    subprocess.run(["make", "build"], cwd=stage, env=env, check=True, start_new_session=True)
    bundle = stage / "docker"
    generated = [
        OVERLAY,
        "envs/enterprise/knowledge-fs.env.example",
        "gateway_configs/knowledge-fs.Caddyfile",
        "doc/KnowledgeFS.md",
    ]
    clients_dir = Path("envs/enterprise/knowledge-fs-vectorstores")
    clients_files = {path.name for path in (bundle / clients_dir).iterdir()}
    assert clients_files == {path.name for path in (ROOT / "docker" / clients_dir).iterdir()}
    generated.extend(clients_dir / name for name in clients_files)
    for name in generated:
        assert (bundle / name).read_bytes() == (ROOT / "docker" / name).read_bytes(), (
            f"Stale generated {name}"
        )
    shutil.copyfile(bundle / ".env.example", bundle / ".env")

    def render(*options):
        command = ["docker", "compose", "--env-file", ".env", "-f", "docker-compose.yaml", *options]
        output = subprocess.check_output(command + ["config", "--format", "json"], cwd=bundle, env=env)
        return json.loads(output)["services"]

    default = render()
    assert "knowledge_fs" not in default
    assert "ENABLE_TOKENIZER_GSE_CH" not in default["weaviate"]["environment"]
    assert default["api"]["environment"].get("KNOWLEDGE_FS_ENABLED", "false") == "false"

    # The base file also has a profile-gated community runtime. The EE service
    # must start without that profile or any of its credentials and workers.
    (bundle / "envs/core-services/knowledge-fs.env").write_text("COMMUNITY_SECRET=community-only\n")
    fixture = {
        "KNOWLEDGE_FS_TLS_HOST": "kfs.example.test",
        "KNOWLEDGE_FS_TLS_CERTS_DIR": str(stage),
        "KNOWLEDGE_FS_DATABASE_URL": "postgresql://runtime@db/knowledgefs",
        "KNOWLEDGE_FS_MIGRATION_DATABASE_URL": "postgresql://migration@db/knowledgefs",
        "KNOWLEDGE_FS_CAPABILITY_V2_SIGNING_KID": "test-kid",
        "KNOWLEDGE_FS_CAPABILITY_V2_PRIVATE_KEY_PEM": "test-private-signing-key",
        "KNOWLEDGE_FS_CAPABILITY_V2_PUBLIC_JWKS": "'{\"keys\":[]}'",
        "DURABLE_DELETION_HMAC_KEY_BASE64": "test-deletion-key",
    }
    (bundle / "envs/enterprise/knowledge-fs.env").write_text(
        "".join(f"{key}={value}\n" for key, value in fixture.items())
    )
    with (bundle / ".env").open("a") as shared:
        shared.write(
            "\nENTERPRISE_API_SECRET_KEY=test-license-secret\nPLUGIN_DIFY_INNER_API_KEY=test-plugin-secret\n"
            "SSRF_PROXY_ALLOW_PRIVATE_DOMAINS=other.example.test\n"
        )
    services = render("--env-file", "envs/enterprise/knowledge-fs.env", "-f", OVERLAY)
    version = (ROOT / ".versions").read_text().strip().split("=", 1)[1]
    runtime, migrate = services["knowledge_fs"], services["knowledge_fs_migrate"]
    assert "COMMUNITY_SECRET" not in runtime["environment"]
    assert "worker_knowledge_fs_upgrade" not in services
    assert "knowledge_fs_document_worker" not in services
    assert not runtime.get("profiles")
    assert runtime["image"] == migrate["image"] == f"langgenius/dify-ee-knowledge-fs:{version}"
    assert runtime["depends_on"]["knowledge_fs_migrate"]["condition"] == "service_completed_successfully"
    assert migrate["environment"] == {"DATABASE_URL": fixture["KNOWLEDGE_FS_MIGRATION_DATABASE_URL"]}
    assert runtime["environment"]["DATABASE_URL"] == fixture["KNOWLEDGE_FS_DATABASE_URL"]
    assert (
        runtime["environment"]["DURABLE_DELETION_HMAC_KEY_BASE64"]
        == fixture["DURABLE_DELETION_HMAC_KEY_BASE64"]
    )
    assert runtime["environment"]["KNOWLEDGE_FS_CAPABILITY_V2_PUBLIC_JWKS"] == '{"keys":[]}'
    assert services["knowledge_fs_control_worker"]["environment"]["CELERY_WORKER_POOL"] == "prefork"
    assert set(services["ssrf_proxy"]["environment"]["SSRF_PROXY_ALLOW_PRIVATE_DOMAINS"].split()) == {
        fixture["KNOWLEDGE_FS_TLS_HOST"],
        "other.example.test",
    }

    clients = {"api", "worker", "worker_beat", "knowledge_fs_control_worker"}
    private_key = "KNOWLEDGE_FS_CAPABILITY_V2_PRIVATE_KEY_PEM"
    for name, service in services.items():
        values = service.get("environment", {})
        if name in clients:
            assert values[private_key] == fixture[private_key]
            assert values["KNOWLEDGE_FS_BASE_URL"] == "https://kfs.example.test"
        else:
            assert private_key not in values, f"Signing key exposed to {name}"
        if name != "knowledge_fs":
            assert "DURABLE_DELETION_HMAC_KEY_BASE64" not in values, f"Deletion key exposed to {name}"

    check_vector_clients(bundle, render, fixture)


def check_vector_clients(bundle, render, fixture):
    # Include client settings for other stores and unrelated credentials to catch accidental forwarding.
    clients = {
        "weaviate": {"WEAVIATE_ENDPOINT": "https://weaviate.test", "WEAVIATE_API_KEY": "w-key"},
        "qdrant": {"QDRANT_URL": "https://qdrant.test:6333", "QDRANT_API_KEY": "q-key"},
        "elasticsearch": {
            "ELASTICSEARCH_HOST": "search.test",
            "ELASTICSEARCH_PORT": "9243",
            "ELASTICSEARCH_USERNAME": "reader",
            "ELASTICSEARCH_PASSWORD": "es-key",
            "ELASTICSEARCH_USE_CLOUD": "true",
            "ELASTICSEARCH_CLOUD_URL": "https://cloud.test",
            "ELASTICSEARCH_API_KEY": "cloud-key",
        },
        "pgvector": {
            "PGVECTOR_HOST": "vectors.test",
            "PGVECTOR_PORT": "6432",
            "PGVECTOR_USER": "indexer",
            "PGVECTOR_PASSWORD": "pg-client",
            "PGVECTOR_DATABASE": "vectors",
            "PGVECTOR_MAX_CONNECTION": "9",
            "PGVECTOR_SSLMODE": "verify-full",
            "PGVECTOR_PG_BIGM": "true",
        },
    }
    private = {
        "SECRET_KEY": "never-forward",
        "WEAVIATE_AUTHENTICATION_APIKEY_ALLOWED_KEYS": "admin-keys",
        "QDRANT__SERVICE__API_KEY": "qdrant-server",
        "ELASTIC_PASSWORD": "server",
        "PGVECTOR_POSTGRES_PASSWORD": "pg-server",
        "PGVECTOR_PGUSER": "pg-admin",
        "POSTGRES_PASSWORD": "metadata-password",
        "OTHER_PROVIDER_API_KEY": "unrelated",
    }
    all_clients = {name: value for client in clients.values() for name, value in client.items()}
    root = bundle / ".env"
    original = root.read_text()
    options = ("--env-file", "envs/enterprise/knowledge-fs.env", "-f", OVERLAY)

    def configure(provider, values):
        with root.open("w") as output:
            output.write(f"VECTOR_STORE={provider}\n{original}\n")
            for key, value in values.items():
                output.write(f"{key}='{value}'\n")

    def check(services, provider, expected):
        runtime = services["knowledge_fs"]["environment"]
        assert runtime.get("VECTOR_STORE") == provider, f"{provider} selector missing or incorrect"
        for key, value in expected.items():
            for service in ("knowledge_fs", "api", "worker", "worker_beat", "knowledge_fs_control_worker"):
                actual = services[service]["environment"].get(key)
                if (
                    service == "knowledge_fs"
                    and expected.get("ELASTICSEARCH_USE_CLOUD") == "true"
                    and key == "ELASTICSEARCH_PASSWORD"
                ):
                    assert not actual, "Elastic Cloud inherited a basic-auth password"
                elif (
                    service == "knowledge_fs"
                    and expected.get("ELASTICSEARCH_USE_CLOUD") == "false"
                    and key == "ELASTICSEARCH_API_KEY"
                ):
                    assert not actual, "Basic auth inherited a cloud API key"
                else:
                    assert actual == value, f"{service}.{key}"
        for key in (private.keys() | all_clients.keys()) - expected.keys():
            assert key not in runtime, f"{key} exposed to KnowledgeFS"
        assert runtime["DATABASE_URL"] == fixture["KNOWLEDGE_FS_DATABASE_URL"]
        assert services["knowledge_fs_migrate"]["environment"] == {
            "DATABASE_URL": fixture["KNOWLEDGE_FS_MIGRATION_DATABASE_URL"]
        }

    defaults = {
        "weaviate": {"WEAVIATE_ENDPOINT": "http://weaviate:8080"},
        "qdrant": {"QDRANT_URL": "http://qdrant:6333"},
        "elasticsearch": {"ELASTICSEARCH_HOST": "elasticsearch", "ELASTICSEARCH_PORT": "9200"},
        "pgvector": {"PGVECTOR_HOST": "pgvector", "PGVECTOR_PORT": "5432", "PGVECTOR_DATABASE": "dify"},
    }
    for provider, names in defaults.items():
        configure(provider, {})
        services = render(*options)
        for key, value in names.items():
            for service in ("knowledge_fs", "api"):
                assert services[service]["environment"].get(key) == value, f"{service}.{key} default"
        if provider == "qdrant":
            server_key = services["qdrant"]["environment"]["QDRANT__SERVICE__API_KEY"]
            assert services["knowledge_fs"]["environment"]["QDRANT_API_KEY"] == server_key
        if provider == "weaviate":
            assert services["weaviate"]["environment"]["ENABLE_TOKENIZER_GSE_CH"] == "true"
            assert services["weaviate"]["working_dir"] == "/go/pkg/mod"
            assert services["weaviate"]["image"].endswith(":1.39.13")
            server_keys = services["weaviate"]["environment"]["AUTHENTICATION_APIKEY_ALLOWED_KEYS"]
            assert services["knowledge_fs"]["environment"]["WEAVIATE_API_KEY"] in server_keys.split(",")
        if provider == "pgvector":
            assert (
                services["knowledge_fs"]["environment"]["PGVECTOR_PASSWORD"]
                == services["pgvector"]["environment"]["POSTGRES_PASSWORD"]
            )
        if provider == "elasticsearch":
            assert (
                services["knowledge_fs"]["environment"]["ELASTICSEARCH_PASSWORD"]
                == services["elasticsearch"]["environment"]["ELASTIC_PASSWORD"]
            )
        configure(provider, {**all_clients, **private})
        check(render(*options), provider, clients[provider])

    basic = {**clients["elasticsearch"], "ELASTICSEARCH_USE_CLOUD": "false"}
    configure("elasticsearch", basic)
    check(render(*options), "elasticsearch", basic)
    for mode in ("True", "1", "False", "0"):
        configure("elasticsearch", {**basic, "ELASTICSEARCH_USE_CLOUD": mode})
        runtime = render(*options)["knowledge_fs"]["environment"]
        active = "ELASTICSEARCH_API_KEY" if mode in ("True", "1") else "ELASTICSEARCH_PASSWORD"
        assert runtime[active] == basic[active]
    configure("qdrant", {"QDRANT_API_KEY": ""})
    assert render(*options)["knowledge_fs"]["environment"]["QDRANT_API_KEY"] == ""
    configure("pgvector", {"PGVECTOR_POSTGRES_PASSWORD": "pg-alias", "PGVECTOR_POSTGRES_DB": "index"})
    pg = render(*options)["knowledge_fs"]["environment"]
    assert pg["PGVECTOR_PASSWORD"] == "pg-alias" and pg["PGVECTOR_DATABASE"] == "index"
    assert "PGVECTOR_POSTGRES_PASSWORD" not in pg

    # The 3.14 root example relies on the implicit Weaviate default in api-worker.defaults.
    root.write_text(original)
    implicit = render(*options)
    assert implicit["knowledge_fs"]["environment"]["VECTOR_STORE"] == "weaviate"
    for key in ("WEAVIATE_API_KEY", "WEAVIATE_ENDPOINT"):
        assert implicit["knowledge_fs"]["environment"][key] == implicit["api"]["environment"][key]
    for unsupported in ("milvus", ""):
        configure(unsupported, {**all_clients, **private})
        check(render(*options), None, {})


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as directory:
        check_bundle(Path(directory))
    print("Verified default and optional Enterprise KnowledgeFS bundle.")
