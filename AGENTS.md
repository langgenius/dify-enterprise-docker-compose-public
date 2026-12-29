# AGENTS.md

## Repo shape — read this before touching anything

- `src/community/` — a vendored copy of `langgenius/dify`'s own `docker/` folder. Replaced
  wholesale by `make pull`, never hand-edited.
- `src/enterprise/` — the only source of truth for enterprise-specific behavior: env
  overlay files (`src/enterprise/envs/*.env`) and Python generator scripts
  (`docker-compose-for-enterprise.py`, `env-for-enterprise.py`) that transform the
  copied community files into the enterprise deployment.
- `docker/` — **fully generated output.** `make build` does `rm -rf docker` and rebuilds
  it from `src/community` + `src/enterprise` every time. Never hand-edit anything under
  `docker/` — changes will silently vanish the next time someone runs `make build`, and
  in the meantime they'll look real (git tracks them) while actually being dead weight
  that a real build blows away. This is the mistake that prompted writing this file:
  a release's env-var and version-tag changes were hand-edited directly into
  `docker/docker-compose.yaml` and `docker/envs/**`, which happened to "work" until the
  next `make build`.
- `.versions` (`VERSION=X.Y.Z`) — the single source of truth for the release version.
  `make build` reads it (via `include .versions` in the Makefile) and the Python
  generator stamps every enterprise image tag and `RELEASE_VERSION` string from it.
  Never sed/hand-bump version strings inside `docker/` — bump `.versions` instead.

## Releasing a new version: end-to-end SOP

### 1. Sync the community layer

```
make pull REF=<dify ref>
```

`REF` must be the same dify ref pinned for this release in `ee-release/versions.lock.yaml`
(the `dify` entry's `ref`, e.g. `release/e-1.16.1`) — that's the community version this
enterprise release is actually built on. This replaces `src/community/*` entirely
(`src/pull_community.sh`: `rm -rf src/community/*`, shallow-clone the ref, copy its
`docker/` folder in). Review the diff — new CE features often bring new services,
env files, or scripts (see "New CE features" below).

### 2. Bump the version

Edit `.versions`: `VERSION=X.Y.Z`.

### 3. Port the behavioral diff from `dify-helm`

The enterprise Helm chart and this repo both express the same enterprise behavior for
two different deployment targets, and both get updated per release. Find what changed:

```
cd dify-helm
git fetch origin main release/X.Y.Z
git diff $(git merge-base release/X.Y.Z origin/main) release/X.Y.Z --stat
```

Classify every changed file/hunk:

- **Kubernetes-only** (CRDs, `sandboxGateway`, anything under `templates/sandbox-gateway/`,
  `plugin_controller`/CRD wiring) — no docker-compose equivalent exists. Skip.
- **`Chart.yaml`/`values.yaml` image-tag bumps** — already handled by step 2 + the
  generator. Skip.
- **Real env/behavioral changes** (new `env:` keys in a `templates/**/*-config.yaml`,
  changed defaults) — port as an enterprise overlay:
  - If the target service already has an `src/enterprise/envs/<service>.env` wired in
    via `env_file` in the generated `docker-compose.yaml` (check
    `docker/envs/enterprise/`), add the var there.
  - If not (e.g. `plugin_daemon` had no enterprise overlay before 3.12.0), you must
    (a) create `src/enterprise/envs/<service>.env`, and (b) add an injection function
    in `src/enterprise/docker-compose-for-enterprise.py` (mirror
    `update_api_worker_shared_env` / `update_plugin_daemon_shared_env`) that appends
    `- path: ./envs/enterprise/<service>.env` / `  required: true` into that service's
    `env_file` list, inserted just before `- ./.env` so a user's own `.env` still wins.
    Wire the new function into `__main__`.

### 4. Rebuild

```
rm -rf docker && make build   # plain rm, not sudo — see gotcha below
```

Watch the output. The Python generator's structural functions (`update_api_section`,
`add_enterprise_services`, etc.) can raise `ValueError` if a regex no longer matches
(e.g. community restructured a file), but `__main__`'s outer `except Exception as e:
print(e)` swallows it and **exits 0 anyway** — a broken partial build looks identical to
a clean one unless you read the printed step-by-step log for `- ... found in file` lines
and confirm every step you expect actually ran.

### 5. Review before committing

```
git diff --stat docker/
```

Confirm: version tags bumped everywhere expected, your ported env vars landed in the
right generated file, and nothing unexpected disappeared.

## Gotchas

- **`sudo rm -rf docker` in `src/build_enterprise.sh`** fails silently in a non-interactive
  shell ("sudo: a password is required") and the script keeps going without actually
  clearing `docker/` first — stale files from a previous build can survive a "clean"
  rebuild. Run `rm -rf docker` yourself first if running non-interactively (an agent,
  CI, etc.), then `make build`.
- **New CE features surface via `make pull` un-enterprise-ified.** E.g. when Agent Apps
  shipped in CE 1.16.0, `make pull` brought in `agent_backend` / `local_sandbox` / agent
  egress proxy using plain community images (`langgenius/dify-agent-backend`,
  `langgenius/dify-agent-local-sandbox`) and no RBAC gating — because nothing in
  `src/enterprise/` had been taught about them yet. After every `make pull`, diff
  `src/community` for wholly new services and decide whether they need an enterprise
  overlay (auth, image rename, RBAC wiring) before they ship as-is. Image renames go in
  `update_community_docker_compose_files()` in `docker-compose-for-enterprise.py`
  (`update_agent_backend_image`/`update_local_sandbox_image` are the template — check
  the matching `dify-helm` `values.yaml` section for the correct `langgenius/dify-ee-*`
  name: `agentBackend.image.repository` for `agent_backend`, `agentRuntime.image.repository`
  for `local_sandbox`, since compose has no sandboxGateway/CRD concept and `local_sandbox`
  is the fallback-runtime equivalent).
- Commit the three logical layers separately when possible: community pull, enterprise
  source changes (env files + generator), regenerated `docker/`. Makes it obvious in
  history whether a diff came from upstream or from an intentional enterprise change.
