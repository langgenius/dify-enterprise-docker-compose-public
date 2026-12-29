from pathlib import Path

from modifier import ENVFileModifier

docker_compose_env_file_path = "docker/.env.example"

community_env_vars = {
    "COMPOSE_PROFILES": "${DB_TYPE:-postgresql},${VECTOR_STORE:-weaviate},unstructured,collaboration",
}

enterprise_env_vars = {
    "CONSOLE_API_URL": "http://console.dify.local",
    "CONSOLE_WEB_URL": "http://console.dify.local",
    "SERVICE_API_URL": "http://api.dify.local",
    "APP_API_URL": "http://app.dify.local",
    "APP_WEB_URL": "http://app.dify.local",
    "FILES_URL": "http://upload.dify.local",
    "TRIGGER_URL": "http://trigger.dify.local",
    "LOG_OUTPUT_FORMAT": "json",
    # Socket.IO endpoint the console browser connects to. Must resolve to the
    # gateway console domain, which routes /socket.io to the api_websocket
    # service. Use wss:// when the gateway serves TLS.
    "NEXT_PUBLIC_SOCKET_URL": "ws://console.dify.local",
}


def write_knowledge_fs_clients():
    """Use the shipped Dify defaults, projecting only the active client's fields."""
    envs = Path("docker/envs")
    target = envs / "enterprise/knowledge-fs-vectorstores"
    target.mkdir(parents=True, exist_ok=True)
    clients = {
        "weaviate": "ENDPOINT API_KEY",
        "qdrant": "URL API_KEY",
        "pgvector": "HOST PORT USER PASSWORD DATABASE MAX_CONNECTION SSLMODE PG_BIGM",
        "elasticsearch": "HOST PORT USERNAME PASSWORD USE_CLOUD CLOUD_URL API_KEY",
    }
    # Docker supplies these only through application defaults or root overrides.
    # Keep credential placeholders out of the generated files.
    optional = {
        "PGVECTOR_MAX_CONNECTION": "5",
        "PGVECTOR_SSLMODE": "disable",
        "ELASTICSEARCH_PORT": "9200",
        "ELASTICSEARCH_USERNAME": "elastic",
        "ELASTICSEARCH_USE_CLOUD": "false",
        "ELASTICSEARCH_CLOUD_URL": "",
        "ELASTICSEARCH_API_KEY": "",
    }
    for provider, fields in clients.items():
        # Reuse Dify's exact Compose expressions, including server aliases for
        # pgvector. Copy only the allowlisted keys from versioned provider files.
        source = envs / "vectorstores" / f"{provider}.defaults"
        defaults = {}
        for line in source.read_text().splitlines():
            key, sep, value = line.partition("=")
            if sep and not key.startswith("#"):
                defaults[key] = value
        lines = [f"VECTOR_STORE={provider}"]
        for field in fields.split():
            key = f"{provider.upper()}_{field}"
            value = defaults[key] if key in defaults else f"${{{key}-{optional[key]}}}"
            lines.append(f"{key}={value}")
        (target / f"{provider}.client.defaults").write_text("\n".join(lines) + "\n")
    (target / "elasticsearch.true.auth").write_text("ELASTICSEARCH_PASSWORD=\n")
    (target / "elasticsearch.false.auth").write_text("ELASTICSEARCH_API_KEY=\n")


if __name__ == "__main__":
    write_knowledge_fs_clients()
    print(
        "------------------------------------------------------------------------"
    )
    print("Updating .env file...")
    ENVFileModifier().open(docker_compose_env_file_path).batch_update_env_vars(
        community_env_vars
    ).batch_append_env_vars(
        enterprise_env_vars, group_comment="Enterprise gateway URLs and logging"
    ).save()
    print(".env file updated successfully!")
    print(
        "------------------------------------------------------------------------"
    )
