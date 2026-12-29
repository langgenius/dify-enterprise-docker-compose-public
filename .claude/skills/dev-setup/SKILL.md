---
name: dev-setup
description: Configure docker-compose.yaml for local development by mounting libdify_verify.wasm and setting FAKE_NID for license bypass. Use after downloading the library or when switching to a new wasm file.
disable-model-invocation: true
---

# Development Library Setup

Configure `docker/docker-compose.yaml` to use the local WASM verification library for the `dify-enterprise` service.

## What This Does

1. Verifies that `lib/libdify_verify.wasm` exists
2. Adds a volume mount for the WASM file
3. Sets the required environment variables:
   - `DIFY_ENTERPRISE_FAKE_NID: "123"`
   - `ENTERPRISE_VERIFY_LIB: "/usr/lib/libdify_verify.wasm"`
   - `ENTERPRISE_LICENSE_SERVER: ${ENTERPRISE_LICENSE_SERVER:-https://license.dify.dev/server}`

> License verification uses a single architecture-independent WASM module. No `amd64_linux` / `arm64_darwin` selection is needed.

## Implementation Steps

### 1. Verify the WASM File Exists

```bash
ls -lh lib/libdify_verify.wasm
```

It is supplied separately by LangGenius.

### 2. Build the Relative Path

```bash
LIB_PATH="../lib/libdify_verify.wasm"
```

### 3. Edit docker-compose.yaml

Update the `dify-enterprise` service in `docker/docker-compose.yaml`:

**Add to volumes section:**
```yaml
volumes:
  - ../lib/libdify_verify.wasm:/usr/lib/libdify_verify.wasm
```

**Add to environment section:**
```yaml
environment:
  DIFY_ENTERPRISE_FAKE_NID: "123"
  ENTERPRISE_VERIFY_LIB: "/usr/lib/libdify_verify.wasm"
  ENTERPRISE_LICENSE_SERVER: ${ENTERPRISE_LICENSE_SERVER:-https://license.dify.dev/server}
```

### 4. Validate

```bash
cd docker && docker compose config --quiet
```

### 5. Report Results

```
✅ Development library configured
   Library: lib/libdify_verify.wasm  →  /usr/lib/libdify_verify.wasm

To start: cd docker && docker compose up -d
```

## Important

- ❌ **DO NOT commit** the modified docker-compose.yaml (it contains dev-only configuration)
- ✅ Use a relative path for the volume mount (`../lib/...`)
- ✅ Always verify the WASM file exists before configuring
- ✅ Preserve existing service configuration

## Reference

- Library documentation: `lib/README.md`
