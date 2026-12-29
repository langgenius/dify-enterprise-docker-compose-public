# Enterprise KnowledgeFS

The optional `docker-compose.knowledge-fs.yaml` overlay adds KnowledgeFS to an Enterprise deployment. Use an EE release with the Dify Capability v2 control plane, KnowledgeFS inner storage/model/datasource APIs, lifecycle and upgrade tasks, and the matching `dify-ee-knowledge-fs` image. The original 3.13.x distribution based on Dify 1.17.x lacks these APIs. Apply the compatible Dify release's own database migrations as part of the upgrade.

When Enterprise RBAC is enabled, use an RBAC image that implements `POST /inner/api/rbac/knowledge-fs/permission-keys/batch` and supports initial space sharing by the Workspace Owner. Dify uses this lookup to filter the spaces visible to each member.

## Prepare the deployment

1. Provision a dedicated database for KnowledgeFS, on PostgreSQL or MySQL. Its owner can run the KnowledgeFS migrations. If using a separate migration role, grant the runtime role access to the resulting tables (and, on PostgreSQL, sequences and schema). Keep the database volume and back it up across upgrades.
   - **PostgreSQL.** Use a `postgresql://` URL for the metadata database. KnowledgeFS 1.1.3 and later support standard PostgreSQL. Earlier builds require the `vector` extension in that database.
   - **MySQL 8.0.19 or newer** (MariaDB and TiDB are refused). Create an empty database, for example `CREATE DATABASE knowledge_fs CHARACTER SET utf8mb4;`, and use a `mysql://` URL. A Dify installation on MySQL can keep KnowledgeFS on the same server. MySQL holds only metadata: vectors and full-text indexes stay in the vector store Dify is configured with, which must be one KnowledgeFS supports. Over a connection without TLS, MySQL 8's default authentication needs `?allowPublicKeyRetrieval=true` appended to the URL; with TLS, append `?ssl={"rejectUnauthorized":true}` instead.
   - The choice is made once. There is no migration of an existing KnowledgeFS database from PostgreSQL to MySQL.
2. Provide a TLS certificate and private key in a directory as `fullchain.pem` and `privkey.pem`. The certificate must cover the chosen internal hostname and chain to a CA trusted by the Dify API and worker containers. Give the gateway container's UID 1001 read access. The overlay serves HTTPS on the private Compose network and registers the hostname there. For certificates issued by an internal CA, follow the private CA setup below.
3. From the deployment directory containing `docker-compose.yaml`, copy `envs/enterprise/knowledge-fs.env.example` to `envs/enterprise/knowledge-fs.env` with permissions `0600`. Fill in the database URL, TLS hostname and certificate directory. For a fresh deployment generate one RSA key pair for signing capabilities and assign it a stable key ID. Store the private PEM as a quoted multiline value. Provide the corresponding public JWK set as single-quoted JSON with the matching `kid`, `alg: RS256` and `use: sig`. Generate the durable deletion key once with `openssl rand -base64 32`. Keep the keys and database credentials across restarts and upgrades.
4. In the existing deployment `.env`, set `ENTERPRISE_API_SECRET_KEY` to the active Enterprise inner API secret and `PLUGIN_DIFY_INNER_API_KEY` to the configured Dify plugin inner API key. Keep the `unstructured` profile enabled or set `KNOWLEDGE_FS_UNSTRUCTURED_API_URL` to the reachable parser. KnowledgeFS uses Dify's object storage, model and datasource services and connects to the configured vector store.

## Vector and full-text storage

Use a KnowledgeFS image with direct vector clients and the matching Dify API. Set `VECTOR_STORE` above `COMPOSE_PROFILES` in the root `.env` to select a backend. If omitted, Dify and KnowledgeFS both use Weaviate. Keep the files under `envs/enterprise/knowledge-fs-vectorstores/` with the deployment. They supply bundled client defaults and pass only the selected client's settings to the KnowledgeFS process, which also runs the embedded document and source jobs. Its metadata database remains separate. The migration job only receives the metadata database URL.

| `VECTOR_STORE` | Dify client settings to reuse in `.env` |
| --- | --- |
| `weaviate` | `WEAVIATE_ENDPOINT`, `WEAVIATE_API_KEY`. The bundled service uses `http://weaviate:8080`. For custom server keys set `WEAVIATE_API_KEY` to a single key from `WEAVIATE_AUTHENTICATION_APIKEY_ALLOWED_KEYS`. The overlay configures the bundled Weaviate service with `ENABLE_TOKENIZER_GSE_CH=true` and working directory `/go/pkg/mod` to load the Chinese dictionary. On an external instance verify `gse_ch` is available before indexing. |
| `qdrant` | `QDRANT_URL`, `QDRANT_API_KEY`. The bundled URL is `http://qdrant:6333`. An explicit empty API key is preserved. |
| `elasticsearch` | Set `ELASTICSEARCH_USE_CLOUD=false` and supply `ELASTICSEARCH_HOST`, `ELASTICSEARCH_PORT`, `ELASTICSEARCH_USERNAME` and `ELASTICSEARCH_PASSWORD`. The bundled client host is `elasticsearch` and its port is `9200`. For Elastic Cloud set `ELASTICSEARCH_USE_CLOUD=true` and use `ELASTICSEARCH_CLOUD_URL` and `ELASTICSEARCH_API_KEY`. Use lowercase `true` or `false` so Compose clears the inactive credential. |
| `pgvector` | Enable the `vector` extension in the vector database named by `PGVECTOR_DATABASE`. Set `PGVECTOR_HOST`, `PGVECTOR_PORT`, `PGVECTOR_USER`, `PGVECTOR_PASSWORD`, `PGVECTOR_DATABASE`. Bundled defaults use `pgvector:5432` and the existing PostgreSQL service aliases. For an external server, specify all client credentials. Optional settings include `PGVECTOR_MAX_CONNECTION`, `PGVECTOR_SSLMODE` (`disable` or `verify-full`) and `PGVECTOR_PG_BIGM`. Enable the latter only with the server extension installed. |

For an external provider, omit its bundled service profile from `COMPOSE_PROFILES`. Confirm network access and certificate trust from KnowledgeFS. Empty or unsupported selectors leave the direct client disabled. Keep the same provider and endpoint when upgrading. Back up both the metadata and vector stores. Changing settings does not migrate existing data. Switching back to a proxy-only image after shared collections receive writes can hide the new records.

## Start or upgrade

When upgrading to an EE build that includes KnowledgeFS 1.1.3 or later, check whether migration `0067` is pending. On PostgreSQL it removes two legacy HNSW indexes and converts old vector columns to text. A populated column can require a table rewrite under an exclusive lock. The migration leaves the extension installed. MySQL records the migration without changing its schema.

1. Back up the metadata and vector stores. Pause writes and allow time for the migration before starting the new API and workers.
2. If any vectors remain in the metadata database, move them to the configured vector store before resuming retrieval. In the new API runtime, set `VECTOR_MIGRATION_TENANT_ID` to the tenant UUID and run `node /workspace/migrate-vectors.mjs` to preview pending rows. After checking the tenant and destination, repeat with `--apply`. Repeat for each affected tenant.

Use Docker Compose 2.35 or newer. The Enterprise overlay replaces the community KnowledgeFS service and runs its own workers. Leave the community `knowledge-fs` and `knowledge-fs-celery` profiles off. Keep `VECTOR_STORE`, vector store client settings, and bundled server settings in the root `.env` (service `env_file` overrides such as `envs/core-services/api-worker.env` or `envs/vectorstores/<provider>.env` do not participate in Compose interpolation).

Exported shell variables take precedence over the root `.env`. Unset stale exports before deployment. Use `config --quiet` for validation because regular `config` output contains credentials.

```sh
kfs_compose() {
  docker compose --env-file .env --env-file envs/enterprise/knowledge-fs.env \
    -f docker-compose.yaml -f docker-compose.knowledge-fs.yaml "$@"
}
kfs_compose config --quiet
kfs_compose up -d
kfs_compose ps -a knowledge_fs_migrate knowledge_fs knowledge_fs_tls knowledge_fs_control_worker
```

The one-shot migrator must exit successfully before the API starts. The migration and API use the same image. After an image update, Compose replaces the migrator and runs pending migrations. KnowledgeFS processes document and source jobs in its embedded engine. The dedicated Dify prefork worker handles workspace lifecycle and legacy dataset upgrades, scheduled by the existing Dify beat service.

Check the TLS and proxy path from the actual Dify API container. A healthy deployment returns HTTP 200. With an active Enterprise license, anonymous requests to a protected KnowledgeFS route return HTTP 401.

```sh
kfs_compose exec api sh -c 'curl -fsS --noproxy "" --proxy "$SSRF_PROXY_HTTPS_URL" "$KNOWLEDGE_FS_BASE_URL/ready"'
```

Before onboarding a workspace, verify a document upload and retrieval through Dify. For rollback, stop the KnowledgeFS API and its control worker, then apply the base Compose file without the overlay and remove the overlay's stopped containers. Retain PostgreSQL data, key material and Dify-owned objects.

## Trust a private certificate authority

Dify's HTTPX client reads `SSL_CERT_FILE` when it opens a verified HTTPS connection through Squid. For a private CA, build a combined bundle from the deployed API image's existing trust roots and your organization's public root certificate. Run this in the deployment directory. Regenerate the bundle after upgrading the API image or rotating the CA.

```sh
docker compose --env-file .env -f docker-compose.yaml run --rm -T --no-deps \
  --entrypoint python api -c 'import certifi, os, pathlib, sys; sys.stdout.buffer.write(pathlib.Path(os.environ.get("SSL_CERT_FILE") or certifi.where()).read_bytes())' \
  > knowledge-fs-ca-bundle.pem
printf '\n' >> knowledge-fs-ca-bundle.pem
cat /path/to/organization-root-ca.pem >> knowledge-fs-ca-bundle.pem
```

Save the following as `docker-compose.knowledge-fs-ca.yaml`.

```yaml
x-knowledge-fs-ca: &knowledge-fs-ca
  configs:
    - source: knowledge_fs_ca
      target: /run/knowledge-fs-ca-bundle.pem
  environment:
    SSL_CERT_FILE: /run/knowledge-fs-ca-bundle.pem

services:
  api: *knowledge-fs-ca
  worker: *knowledge-fs-ca
  worker_beat: *knowledge-fs-ca
  knowledge_fs_control_worker: *knowledge-fs-ca

configs:
  knowledge_fs_ca:
    file: ./knowledge-fs-ca-bundle.pem
```

Pass `-f docker-compose.knowledge-fs-ca.yaml` to `kfs_compose` before the command, for example `kfs_compose -f docker-compose.knowledge-fs-ca.yaml up -d`. Verify the combined trust bundle with the API container's HTTPX client.

```sh
kfs_compose exec -T api python -c '
import os, httpx
with httpx.Client(proxy=os.environ["SSRF_PROXY_HTTPS_URL"]) as client:
    print(client.get(os.environ["KNOWLEDGE_FS_BASE_URL"] + "/ready").raise_for_status().json())
'
```

### Agent Knowledge CLI

If you use the Agent Knowledge CLI, its `agent_backend` HTTPX client connects directly to KnowledgeFS with `trust_env=False`. It reads the agent image's certifi bundle. Get the bundle path and public roots from the same agent image you deploy, then append your internal root. Repeat after upgrading the agent image or rotating the CA.

```sh
agent_python() {
  docker compose --env-file .env -f docker-compose.yaml run --rm -T --no-deps \
    --entrypoint python agent_backend "$@"
}
agent_python -m certifi
agent_python -c 'import certifi, pathlib, sys; sys.stdout.buffer.write(pathlib.Path(certifi.where()).read_bytes())' \
  > knowledge-fs-agent-ca-bundle.pem
printf '\n' >> knowledge-fs-agent-ca-bundle.pem
cat /path/to/organization-root-ca.pem >> knowledge-fs-agent-ca-bundle.pem
```

In `envs/enterprise/knowledge-fs.env`, set `KNOWLEDGE_FS_AGENT_CERTIFI_PATH` to the absolute path printed by `agent_python -m certifi`. Add this entry under the existing `services` key in `docker-compose.knowledge-fs-ca.yaml`, then run `kfs_compose up -d`.

```yaml
  agent_backend:
    volumes:
      - type: bind
        source: ./knowledge-fs-agent-ca-bundle.pem
        target: ${KNOWLEDGE_FS_AGENT_CERTIFI_PATH:?Set the agent image certifi path}
        read_only: true
```
