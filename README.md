# Dify Enterprise Legacy · Docker Compose

**English** · [简体中文](README.zh-CN.md)

Use these scripts and configuration files to generate, upgrade and publish Docker Compose bundles for Dify Enterprise Legacy.

## License and permitted uses

**[Dify Enterprise Legacy License v1.0](LICENSE) (source available)** imposes the following conditions on covered software.

- **Allowed** — Royalty-free internal production use across tenants and workspaces, private modifications, AI-assisted troubleshooting and paid maintenance. Clients must be able to revoke provider access and retain their deployment.
- **Allowed with conditions** — Charge for access to a specific application such as a support bot if customers only access that application’s functionality. Share copies and public forks for free with the license, applicable notices and marked changes. License distributed changes under the same terms.
- **Written permission from LangGenius required** — Selling, renting, paid sublicensing, commercial bundling or offering a hosted substitute to third parties, even for free or through a white-label service or general-purpose platform API. Do not claim official endorsement without authorization.

The license text governs. Separate component licenses and existing service contracts still apply. The Legacy license itself promises no support or security updates.

See the [KnowledgeFS deployment guide](doc/KnowledgeFS.md) to enable the optional knowledge service.

## Upgrading to 3.14

- **Docker Compose v2.35.0 or newer is required.** CE 1.20 moved configuration into per-service `envs/` files and relies on the newer `.env` override precedence.
- **Keep your existing `docker/.env` and `docker/volumes/`** — they carry your settings and data. Do not run `make build` in an existing deployment directory; it replaces `docker/`. Use a clean checkout to generate the distribution.
- **`DIFY_AGENT_LOCAL_SANDBOX_AUTH_TOKEN` is required** for the default local Agent sandbox. If it is not already configured, generate one with `openssl rand -hex 32` and set it in `docker/.env` (the legacy `DIFY_AGENT_SHELLCTL_AUTH_TOKEN` alias is still accepted).
- A dedicated **`worker_evaluation`** service now starts by default (prefork pool, `EVALUATION_WORKER_CONCURRENCY`, default 2).
- **Broker URL / Redis DB are preserved** — existing `CELERY_BROKER_URL` customizations continue to work.
- If you override `CELERY_QUEUES`, either add the new queues (`human_input_delivery`, `human_input_contact_sync`, `ops_trace_v2`, `dataset_summary`, `knowledge_fs_lifecycle`) or remove the override to pick up the new defaults.
- **KnowledgeFS remains opt-in** (`knowledge-fs*` profiles). The optional KnowledgeFS Celery workers need a custom `KNOWLEDGE_FS_WORKER_IMAGE` with the bundled engine; the published EE API image does not include it.

---

## Build a distribution

**Use a clean checkout.** `make pull` replaces `src/community/` and `make build` deletes and recreates `docker/`. Keep live data, local volumes and secrets outside the build directory.

1. Set the Enterprise release number in [.versions](.versions). To refresh the community layer, run `make pull REF=<dify-ref>` with the Dify branch, tag or commit pinned for that release. Review changes to the imported [community files](src/community/).
2. Edit the overlays, generators and upgrade logic in [src/enterprise](src/enterprise/). Direct edits to generated files disappear on rebuild.
3. Run `make build` and inspect the generated [docker](docker/) directory. Check for local data and file permission problems before committing.
4. Update the release notes and sidebar on `gh-pages`. Pushing a version tag triggers the [release workflow](.github/workflows/release.yaml).

## Related repositories

[Enterprise](https://github.com/langgenius/dify-enterprise-legacy-public) · [RBAC](https://github.com/langgenius/dify-rbac-legacy-public) · [Helm](https://github.com/langgenius/dify-enterprise-legacy-helm-public)
