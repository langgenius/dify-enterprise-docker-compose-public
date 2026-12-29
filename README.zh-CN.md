# Dify Enterprise Legacy · Docker Compose

[English](README.md) · **简体中文**

本仓库提供生成、升级和发布旧版 Dify 企业版 Docker Compose 部署包的脚本与配置。

## 许可与用途限制

**[Dify Enterprise Legacy License v1.0](LICENSE)（源码可用，Source Available）** 对所涵盖的软件有以下限制。

- **可以**免费用于内部生产环境，包括多租户和多工作区。可私下修改、使用 AI Agent 排障，也可委托服务商收费部署和维护。客户须能撤销服务商权限并保留部署。
- **可以**向客户提供收费应用，例如客服机器人，前提是客户只能使用该应用的功能。免费分发或公开 Fork 时须附协议、保留声明、标明改动，并按相同条款授权所分发的修改。
- **须另获 LangGenius 书面许可**才能销售、出租、收费再许可、捆绑进商业软件，或向第三方提供同等托管平台，包括免费服务、白标服务和提供通用平台能力的 API。未经授权不得声称获得官方背书。

以上为摘要，详见[中文解读](docs/license.zh-CN.md)和英文协议。单独授权的组件仍按各自条款使用。Legacy 协议本身不承诺技术支持或安全更新，已有服务合同继续有效。

如需启用可选的知识服务，请参阅 [KnowledgeFS 部署指南](doc/KnowledgeFS.md)。

## 升级到 3.14

- **需要 Docker Compose v2.35.0 或以上版本。** 社区版 1.20 将各服务配置移入 `envs/`，并依赖新版的 `.env` 覆盖顺序。
- **保留现有的 `docker/.env` 和 `docker/volumes/`。** 它们包含配置和数据。切勿在现有部署目录中运行 `make build`。
- 默认的本地 Agent 沙箱需要 `DIFY_AGENT_LOCAL_SANDBOX_AUTH_TOKEN`。若尚未配置，请运行 `openssl rand -hex 32` 生成令牌并写入 `docker/.env`。仍兼容旧变量 `DIFY_AGENT_SHELLCTL_AUTH_TOKEN`。
- 默认启动独立的 `worker_evaluation` 服务，采用 prefork 进程池。`EVALUATION_WORKER_CONCURRENCY` 默认为 2。
- 现有的 `CELERY_BROKER_URL` 和 Redis 数据库配置继续生效。
- 如果设置过 `CELERY_QUEUES`，请加入 `human_input_delivery`、`human_input_contact_sync`、`ops_trace_v2`、`dataset_summary` 和 `knowledge_fs_lifecycle`，或移除覆盖以采用新默认值。
- KnowledgeFS 通过 `knowledge-fs*` 配置组按需启用。它的 Celery 工作进程需要包含引擎的自定义 `KNOWLEDGE_FS_WORKER_IMAGE`，已发布的企业版 API 镜像不含该引擎。

## 构建部署包

**请在干净的工作副本中构建。** `make pull` 会替换 `src/community/`，`make build` 会删除并重建 `docker/`。生产数据、本地卷和密钥应放在构建目录之外。

1. 在 [.versions](.versions) 设置企业版版本号。更新社区版文件时，运行 `make pull REF=<dify-ref>`，指定该版本对应的 Dify 分支、标签或提交，检查[导入文件](src/community/)的差异。
2. 在 [src/enterprise](src/enterprise/) 修改覆盖配置、生成脚本和升级逻辑。直接改动生成文件会在下次构建时丢失。
3. 运行 `make build`，检查 [docker](docker/) 目录中的构建产物。提交前排查本地数据残留和文件权限问题。
4. 在 `gh-pages` 更新发布说明和侧边栏。推送版本标签会触发[发布工作流](.github/workflows/release.yaml)。

## 相关仓库

[企业版主仓库](https://github.com/langgenius/dify-enterprise-legacy-public) · [权限服务](https://github.com/langgenius/dify-rbac-legacy-public) · [Helm](https://github.com/langgenius/dify-enterprise-legacy-helm-public)
