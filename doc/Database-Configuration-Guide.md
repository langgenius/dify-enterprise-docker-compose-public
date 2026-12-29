# Dify Enterprise Database Configuration Guide

This guide explains how to configure the database for Dify Enterprise Docker Compose deployment. Dify Enterprise supports two connection modes and three database engines.

## Table of Contents

1. [Architecture Overview](#architecture-overview)
2. [Environment Variables Reference](#environment-variables-reference)
   - [Community Services (Dify API / Worker)](#community-services-dify-api--worker)
   - [Enterprise Services](#enterprise-services)
3. [Mode 1: Compose Built-in Database](#mode-1-compose-built-in-database)
   - [Option A: PostgreSQL (Default)](#option-a-postgresql-default)
   - [Option B: MySQL](#option-b-mysql)
4. [Mode 2: External Database](#mode-2-external-database)
   - [Option A: External PostgreSQL](#option-a-external-postgresql)
   - [Option B: External MySQL](#option-b-external-mysql)
   - [Option C: External TiDB](#option-c-external-tidb)
5. [Database Initialization](#database-initialization)
6. [Frequently Asked Questions](#frequently-asked-questions)

---

## Architecture Overview

Dify Enterprise uses a **single database instance with multiple databases**. All community and enterprise services connect to the same database server, but each service uses its own database:

| Database | Default Name   | Used By                                  |
|----------|----------------|------------------------------------------|
| Dify     | `dify`         | Community API / Worker / Plugin Daemon, Enterprise services |
| Enterprise | `enterprise` | dify-enterprise, dify-audit, dify-plugin-manager, dify-enterprise-collector |
| Audit    | `audit`        | dify-audit                               |
| Plugin   | `dify_plugin`  | Plugin Daemon, dify-plugin-manager       |

There are two sets of environment variables because community and enterprise services read configuration differently:

- **Community services** (api, worker, worker_beat, plugin_daemon) use the community variable naming convention (`DB_TYPE`, `DB_USERNAME`, `DB_PASSWORD`, etc.).
- **Enterprise services** (dify-enterprise, dify-audit, dify-plugin-manager, dify-enterprise-collector) use a unified `db_instance` configuration structure (`DB_ENGINE`, `DB_USER`, `DB_PASS`, etc.).

Both sets of variables must point to the **same database instance**.

---

## Environment Variables Reference

### Community Services (Dify API / Worker)

These variables are defined in the `Database Configuration` section of `.env`. They control the community Dify services and **should not be removed**.

| Variable       | Description                        | PostgreSQL Default | MySQL Default  |
|----------------|------------------------------------|--------------------|----------------|
| `DB_TYPE`      | Database type                      | `postgresql`       | `mysql`        |
| `DB_USERNAME`  | Database username                  | `postgres`         | `root`         |
| `DB_PASSWORD`  | Database password                  | `difyai123456`     | `difyai123456` |
| `DB_HOST`      | Database hostname                  | `db_postgres`      | `db_mysql`     |
| `DB_PORT`      | Database port                      | `5432`             | `3306`         |
| `DB_DATABASE`  | Database name for Dify core        | `dify`             | `dify`         |

### Enterprise Services

These variables are defined in the `Enterprise DB Configuration` section of `.env`. They control all enterprise-exclusive services.

**Connection Parameters (shared instance):**

| Variable      | Description                         | PostgreSQL Default | MySQL/TiDB Default |
|---------------|-------------------------------------|--------------------|--------------------|
| `DB_ENGINE`   | Database engine (`postgres`/`mysql`)| `postgres`         | `mysql`            |
| `DB_HOST`     | Database hostname                   | `db_postgres`      | `db_mysql` or external host |
| `DB_PORT`     | Database port                       | `5432`             | `3306` (MySQL) / `4000` (TiDB) |
| `DB_USER`     | Database username                   | `postgres`         | `root`             |
| `DB_PASS`     | Database password                   | `difyai123456`     | `difyai123456`     |
| `DB_TZ`       | Timezone                            | `UTC`              | `UTC`              |

**PostgreSQL Dialect Options:**

| Variable        | Description                      | Default        |
|-----------------|----------------------------------|----------------|
| `DB_SSL_MODE`   | SSL mode for PostgreSQL          | `disable`      |
| `DB_URI_SCHEME` | Connection URI scheme            | `postgresql`   |
| `DB_EXTRAS`     | Extra connection parameters      | (empty)        |

**MySQL/TiDB Dialect Options:**

| Variable    | Description                                | Default                                       |
|-------------|--------------------------------------------|-----------------------------------------------|
| `DB_PARAMS` | MySQL connection parameters (query string)  | `charset=utf8mb4&parseTime=true&loc=UTC`      |
| `DB_TLS`    | Enable TLS for MySQL connection             | `false`                                       |

**Database Names:**

| Variable             | Description           | Default        |
|----------------------|-----------------------|----------------|
| `DIFY_DB_NAME`       | Dify core database    | `dify`         |
| `ENTERPRISE_DB_NAME` | Enterprise database   | `enterprise`   |
| `AUDIT_DB_NAME`      | Audit log database    | `audit`        |
| `PLUGIN_DB_NAME`     | Plugin database       | `dify_plugin`  |

**Per-Database Credentials (Optional):**

Each logical database can optionally use its own username and password. When left empty (the default), the service falls back to the global `DB_USER` / `DB_PASS` defined above.

| Variable              | Description                          | Default                     |
|-----------------------|--------------------------------------|-----------------------------|
| `DIFY_DB_USER`        | Username for the Dify database       | (empty, falls back to `DB_USER`) |
| `DIFY_DB_PASS`        | Password for the Dify database       | (empty, falls back to `DB_PASS`) |
| `ENTERPRISE_DB_USER`  | Username for the Enterprise database | (empty, falls back to `DB_USER`) |
| `ENTERPRISE_DB_PASS`  | Password for the Enterprise database | (empty, falls back to `DB_PASS`) |
| `AUDIT_DB_USER`       | Username for the Audit database      | (empty, falls back to `DB_USER`) |
| `AUDIT_DB_PASS`       | Password for the Audit database      | (empty, falls back to `DB_PASS`) |
| `PLUGIN_DB_USER`      | Username for the Plugin database     | (empty, falls back to `DB_USER`) |
| `PLUGIN_DB_PASS`      | Password for the Plugin database     | (empty, falls back to `DB_PASS`) |

---

## Mode 1: Compose Built-in Database

In this mode, Docker Compose starts a database container alongside the application. The `COMPOSE_PROFILES` variable controls which database container is activated.

### Option A: PostgreSQL (Default)

This is the zero-configuration default. No changes are needed in `.env`.

**Key defaults:**

```bash
# Community
DB_TYPE=postgresql
DB_USERNAME=postgres
DB_PASSWORD=difyai123456
DB_HOST=db_postgres
DB_PORT=5432
DB_DATABASE=dify

# Enterprise
DB_ENGINE="postgres"
DB_HOST="db_postgres"
DB_PORT="5432"
DB_USER="postgres"
DB_PASS="difyai123456"

# COMPOSE_PROFILES will include "postgresql" to start db_postgres container
```

Start the services:

```bash
docker compose up -d
```

The `db_postgres` container will:
1. Start a PostgreSQL 15 instance
2. Create the `dify` database automatically (via `POSTGRES_DB`)
3. Run `dify-postgresql-init.sql` to create `enterprise` and `audit` databases

### Option B: MySQL

Edit `.env` to switch to MySQL:

```bash
# ---- Community Services ----
DB_TYPE=mysql
DB_USERNAME=root
DB_PASSWORD=difyai123456
DB_HOST=db_mysql
DB_PORT=3306
DB_DATABASE=dify

# ---- Enterprise Services ----
DB_ENGINE="mysql"
DB_HOST="db_mysql"
DB_PORT="3306"
DB_USER="root"
DB_PASS="difyai123456"

# ---- Profiles ----
# Make sure COMPOSE_PROFILES starts with "mysql" instead of "postgresql"
# The default template uses ${DB_TYPE:-postgresql}, so setting DB_TYPE=mysql is sufficient.
```

Start the services:

```bash
docker compose up -d
```

The `db_mysql` container will:
1. Start a MySQL 8.0 instance
2. Create the `dify` database automatically (via `MYSQL_DATABASE`)
3. Run `dify-mysql-init.sql` to create `enterprise` and `audit` databases

> **Note:** For MySQL, only the `root` user is supported for the community services at this time.

---

## Mode 2: External Database

In this mode, you use an externally managed database (e.g., AWS RDS, Alibaba Cloud, self-hosted, or TiDB Cloud). The Compose built-in database containers are not needed.

### Common Steps for All External Databases

1. **Remove database profile from COMPOSE_PROFILES** (optional but recommended):

   Edit the `COMPOSE_PROFILES` line in `.env` to exclude the database type, so the built-in database container does not start:

   ```bash
   # Before (default):
   COMPOSE_PROFILES="${DB_TYPE:-postgresql},${VECTOR_STORE},unstructured"

   # After (remove DB type, keep only vector store and unstructured):
   COMPOSE_PROFILES="${VECTOR_STORE},unstructured"
   ```

   > If you skip this step, the built-in database container will start but remain unused. This wastes resources but does not cause errors because enterprise services use `required: false` for database dependencies.

2. **Ensure the external database has the required databases created:**
   - `dify` (or your custom name)
   - `enterprise`
   - `audit`
   - `dify_plugin`

### Option A: External PostgreSQL

```bash
# ---- Community Services ----
DB_TYPE=postgresql
DB_USERNAME=your_pg_user
DB_PASSWORD=your_pg_password
DB_HOST=your-pg-host.example.com
DB_PORT=5432
DB_DATABASE=dify

# ---- Enterprise Services ----
DB_ENGINE="postgres"
DB_HOST="your-pg-host.example.com"
DB_PORT="5432"
DB_USER="your_pg_user"
DB_PASS="your_pg_password"
DB_TZ="UTC"
DB_SSL_MODE="require"
DB_URI_SCHEME="postgresql"
DB_EXTRAS=""

# Database names (adjust if your DBA uses different names)
DIFY_DB_NAME="dify"
ENTERPRISE_DB_NAME="enterprise"
AUDIT_DB_NAME="audit"
PLUGIN_DB_NAME="dify_plugin"

# Per-database credentials (optional, leave empty to use DB_USER/DB_PASS for all)
# DIFY_DB_USER="dify_user"
# DIFY_DB_PASS="dify_password"
# ENTERPRISE_DB_USER="enterprise_user"
# ENTERPRISE_DB_PASS="enterprise_password"
# AUDIT_DB_USER="audit_user"
# AUDIT_DB_PASS="audit_password"
# PLUGIN_DB_USER="plugin_user"
# PLUGIN_DB_PASS="plugin_password"
```

### Option B: External MySQL

```bash
# ---- Community Services ----
DB_TYPE=mysql
DB_USERNAME=root
DB_PASSWORD=your_mysql_password
DB_HOST=your-mysql-host.example.com
DB_PORT=3306
DB_DATABASE=dify

# ---- Enterprise Services ----
DB_ENGINE="mysql"
DB_HOST="your-mysql-host.example.com"
DB_PORT="3306"
DB_USER="root"
DB_PASS="your_mysql_password"
DB_TZ="UTC"
DB_PARAMS="charset=utf8mb4&parseTime=true&loc=UTC"
DB_TLS="true"

# Database names
DIFY_DB_NAME="dify"
ENTERPRISE_DB_NAME="enterprise"
AUDIT_DB_NAME="audit"
PLUGIN_DB_NAME="dify_plugin"

# Per-database credentials (optional, leave empty to use DB_USER/DB_PASS for all)
# DIFY_DB_USER="dify_user"
# DIFY_DB_PASS="dify_password"
# ENTERPRISE_DB_USER="enterprise_user"
# ENTERPRISE_DB_PASS="enterprise_password"
# AUDIT_DB_USER="audit_user"
# AUDIT_DB_PASS="audit_password"
# PLUGIN_DB_USER="plugin_user"
# PLUGIN_DB_PASS="plugin_password"
```

### Option C: External TiDB

TiDB is wire-compatible with the MySQL protocol. From the application's perspective, connecting to TiDB is identical to connecting to MySQL -- only the host address and port differ.

```bash
# ---- Community Services ----
# Community uses DB_TYPE=mysql for TiDB (MySQL protocol compatible)
DB_TYPE=mysql
DB_USERNAME=root
DB_PASSWORD=your_tidb_password
DB_HOST=your-tidb-host.example.com
DB_PORT=4000
DB_DATABASE=dify

# ---- Enterprise Services ----
DB_ENGINE="mysql"
DB_HOST="your-tidb-host.example.com"
DB_PORT="4000"
DB_USER="root"
DB_PASS="your_tidb_password"
DB_TZ="UTC"
DB_PARAMS="charset=utf8mb4&parseTime=true&loc=UTC"
DB_TLS="true"

# Database names
DIFY_DB_NAME="dify"
ENTERPRISE_DB_NAME="enterprise"
AUDIT_DB_NAME="audit"
PLUGIN_DB_NAME="dify_plugin"

# Per-database credentials (optional, leave empty to use DB_USER/DB_PASS for all)
# DIFY_DB_USER="dify_user"
# DIFY_DB_PASS="dify_password"
# ENTERPRISE_DB_USER="enterprise_user"
# ENTERPRISE_DB_PASS="enterprise_password"
# AUDIT_DB_USER="audit_user"
# AUDIT_DB_PASS="audit_password"
# PLUGIN_DB_USER="plugin_user"
# PLUGIN_DB_PASS="plugin_password"
```

> **TiDB Cloud users:** The default TiDB Serverless port is `4000`. Enable `DB_TLS="true"` as TiDB Cloud requires TLS connections. Adjust `DB_PARAMS` if you need additional connection parameters specific to your TiDB cluster.

---

## Database Initialization

### Compose Built-in Mode

When using the Compose built-in database, initialization is automatic:

- **PostgreSQL**: `dify-postgresql-init.sql` runs on first container start, creating the `enterprise` and `audit` databases.
- **MySQL**: `dify-mysql-init.sql` runs on first container start, creating the `enterprise` and `audit` databases.

The main application database (`dify`) and plugin database (`dify_plugin`) are created by the application services themselves during startup/migration.

### External Database Mode

You must manually create the required databases before starting Dify:

**PostgreSQL:**

```sql
CREATE DATABASE dify;
CREATE DATABASE enterprise;
CREATE DATABASE audit;
-- dify_plugin is created automatically by the plugin daemon on first startup
```

**MySQL / TiDB:**

```sql
CREATE DATABASE IF NOT EXISTS dify;
CREATE DATABASE IF NOT EXISTS enterprise;
CREATE DATABASE IF NOT EXISTS audit;
-- dify_plugin is created automatically by the plugin daemon on first startup
```

---

## Frequently Asked Questions

### Q: Why are there two sets of database variables?

Community services (Dify API, Worker) are open-source Python applications that use their own configuration convention (`DB_TYPE`, `DB_USERNAME`, etc.). Enterprise services (dify-enterprise, dify-audit, dify-plugin-manager, dify-enterprise-collector) are Go-based services that use a unified `db_instance` configuration structure (`DB_ENGINE`, `DB_USER`, etc.). Both sets must point to the same database instance.

### Q: Can I use different database engines for community and enterprise services?

No. All services share the same database instance. If you set `DB_TYPE=mysql` for community services, you must also set `DB_ENGINE="mysql"` for enterprise services.

### Q: What is the difference between `DB_TYPE` and `DB_ENGINE`?

- `DB_TYPE` is used by community services and also controls which Compose database container profile is activated.
- `DB_ENGINE` is used exclusively by enterprise services to select the database driver.

Both should be set to compatible values: `DB_TYPE=postgresql` corresponds to `DB_ENGINE="postgres"`, and `DB_TYPE=mysql` corresponds to `DB_ENGINE="mysql"`.

### Q: Do I need to change `COMPOSE_PROFILES` when using an external database?

It is recommended but not required. If you do not remove the database type from `COMPOSE_PROFILES`, the built-in database container will start but remain unused. Enterprise services use `required: false` in their `depends_on`, so they will not be blocked by the unused container.

### Q: How does TiDB work if there is no `tidb` option for `DB_ENGINE`?

TiDB is fully compatible with the MySQL wire protocol. Set `DB_ENGINE="mysql"` and `DB_TYPE=mysql`, then point `DB_HOST` and `DB_PORT` to your TiDB instance. No special driver or engine type is needed.

### Q: Can I customize the database names?

Yes. Modify the `*_DB_NAME` variables in the Enterprise DB Configuration section and ensure the corresponding databases exist in your database instance. For the community `dify` database, change `DB_DATABASE` as well.

### Q: Can I use separate credentials for each logical database?

Yes. Set the `*_DB_USER` and `*_DB_PASS` variables for the databases that need dedicated credentials (e.g., `ENTERPRISE_DB_USER`, `ENTERPRISE_DB_PASS`). Any variable left empty will automatically fall back to the global `DB_USER` / `DB_PASS`. This allows least-privilege access control in production environments where each database has its own user.

### Q: How do I enable SSL/TLS for database connections?

`DB_SSL_MODE` is the unified SSL mode variable used across all services. It accepts two values: `disable` (default) and `require`.

- **PostgreSQL**: Set `DB_SSL_MODE="require"` to enable SSL, or `DB_SSL_MODE="disable"` to disable it.
- **MySQL/TiDB**: Set `DB_TLS="true"` for enterprise services. The application internally maps `DB_TLS=true` to `DB_SSL_MODE=require` and `DB_TLS=false` to `DB_SSL_MODE=disable`.
- **Community services** (api, worker, plugin_daemon): SSL is controlled by `DB_SSL_MODE` in the shared environment variables, regardless of the database engine.
