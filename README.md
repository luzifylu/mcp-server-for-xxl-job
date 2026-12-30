<div align="center">
  <img src="assets/mark.svg" width="80" height="80" alt="">
  <h1>MCP Server for XXL-JOB</h1>
  <p>在 AI 客户端里查任务、读执行日志，管理 XXL-JOB 调度。</p>

[![CI](https://github.com/luzifylu/mcp-server-for-xxl-job/actions/workflows/test.yml/badge.svg?branch=main)](https://github.com/luzifylu/mcp-server-for-xxl-job/actions/workflows/test.yml)
[![Python 3.12](https://img.shields.io/badge/Python-3.12-3776AB?logo=python&logoColor=white)](Dockerfile)
[![Docker Compose](https://img.shields.io/badge/Docker-Compose-1676D2?logo=docker&logoColor=white)](docker-compose.yml)
[![License](https://img.shields.io/badge/License-Apache--2.0-167568)](LICENSE)

[English](README.en.md) · [工具手册](docs/tools.md) · [兼容性](docs/compatibility.md) · [安全说明](SECURITY.md)
</div>

连好以后，你可以直接问 AI：

> 帮我看一下「每日对账」最近一次跑成功了吗？如果失败了，查一下原因。只查看，不要重跑。

这个项目把 AI 客户端连接到已有的 XXL-JOB 调度中心（XXL-JOB Admin）。你需要一个能登录调度中心的账号，以及支持 Streamable HTTP 和自定义请求头的 MCP 客户端。

| 你已有的地址 | 从哪里开始 |
| --- | --- |
| XXL-JOB 后台地址，例如 `http://192.0.2.20:8080/xxl-job-admin` | [用 Docker 启动服务](#用-docker-启动服务)，再连接客户端 |
| 本项目的服务地址，以 `/mcp` 结尾 | 直接[连接客户端](#连接客户端)，可以跳过 Docker 安装 |

## 用 Docker 启动服务

可以在本机或服务器上运行。一个容器连接一套调度中心，账号密码只需在客户端填写。

### 第一步，下载项目

确认已安装 Git 和 Docker Compose。在终端中运行以下命令。已有 `.env` 时跳过最后一行，避免覆盖配置。

```sh
git clone https://github.com/luzifylu/mcp-server-for-xxl-job.git
cd mcp-server-for-xxl-job
cp .env.example .env
```

### 第二步，填写调度中心地址

用文本编辑器打开项目目录下的 `.env`。在本机使用时，只需把第一行的示例地址换成你的 XXL-JOB 后台根地址。

```dotenv
XXL_JOB_ADMIN_URL=http://192.0.2.20:8080/xxl-job-admin
MCP_BIND_IP=127.0.0.1
MCP_PORT=8765
```

- 如果登录页地址以 `/xxl-job-admin/toLogin` 结尾，保留到 `/xxl-job-admin` 即可。
- 如果调度中心也运行在这台电脑上，请填写容器能访问的主机地址。容器里的 `127.0.0.1` 指向容器自身。
- 如果要从另一台设备连接，把 `MCP_BIND_IP` 改为运行 Docker 的主机内网 IP，例如 `192.0.2.10`。只允许可信设备访问该端口。

### 第三步，启动服务

在项目目录中运行以下命令，首次启动需要下载镜像和依赖。

```sh
docker compose up -d --build --wait
docker compose ps
```

看到 `mcp` 显示 `healthy` 后，就可以连接客户端了。以后修改 `.env` 后，运行 `docker compose up -d --force-recreate --wait` 让配置生效。

## 连接客户端

> [!WARNING]
> HTTP 会明文传输账号密码。仅在本机、隔离网络或加密 VPN 中使用，避免将服务暴露到公网。只在可信客户端中填写密码，不要发送到对话或 Issue。

### 第一步，确认服务地址

本机使用默认配置时，客户端填 `http://127.0.0.1:8765/mcp`。跨设备连接时，换成服务所在主机的实际地址和端口，例如 `http://192.0.2.10:8765/mcp`。

在浏览器中把地址末尾的 `/mcp` 换成 `/healthz`，例如打开 [本机健康检查](http://127.0.0.1:8765/healthz)。看到 `{"status":"ok"}` 表示服务可以访问。最后还需要查询一次任务，才能验证 XXL-JOB 地址和账号。

### 第二步，在 AI 客户端添加服务

在客户端设置里找到 **MCP**。看你面前是哪种输入方式，**只选一种**。

**有“添加远程服务”表单**，按下表填写。请求头（Headers）是成对填写的名称和值，左边的名称原样复制。

| 输入框 | 填什么 |
| --- | --- |
| 名称 | `xxl-job` |
| 连接类型 | `Streamable HTTP` |
| URL | 本机默认填 `http://127.0.0.1:8765/mcp`，已有服务填实际 MCP 地址 |
| 请求头 `X-XXL-User` | 你的 XXL-JOB 用户名 |
| 请求头 `X-XXL-Password` | 你的 XXL-JOB 密码 |
| 请求头 `X-XXL-Alarm-Email` | 选填。新建任务的默认告警邮箱，第一次使用可以不加 |

<details>
<summary><strong>看到 JSON 配置框？点这里复制配置</strong></summary>

连接其他地址时修改 `url`。把 `<个人账号>` 和 `<个人密码>` 连同尖括号一起替换，保留双引号。邮箱留空即可。

```json
{
  "mcpServers": {
    "xxl-job": {
      "url": "http://127.0.0.1:8765/mcp",
      "headers": {
        "X-XXL-User": "<个人账号>",
        "X-XXL-Password": "<个人密码>",
        "X-XXL-Alarm-Email": ""
      }
    }
  }
}
```

如果配置里已经有 `mcpServers`，只往它里面增加 `xxl-job` 这一项，保留原来的其他服务。JSON 里的密码会以明文保存，优先用客户端提供的密钥功能，不要把配置提交到 Git。

</details>

<details>
<summary><strong>用 Codex 的 config.toml？点这里看配置</strong></summary>

打开个人配置文件。Windows 默认路径是 `%USERPROFILE%\.codex\config.toml`，macOS 和 Linux 默认路径是 `~/.codex/config.toml`。将以下内容加到文件末尾。如果已有 `[mcp_servers.xxl-job]`，修改现有条目即可。

```toml
[mcp_servers.xxl-job]
url = "http://127.0.0.1:8765/mcp"
env_http_headers = { "X-XXL-User" = "XXL_USER", "X-XXL-Password" = "XXL_PASSWORD" }
```

连接其他地址时修改 `url`。这里的 `XXL_USER` 和 `XXL_PASSWORD` 是环境变量名，需在启动 Codex 的环境中设置。Windows 用户可以在开始菜单搜索“编辑账户的环境变量”，在“用户变量”中新建这两个变量，值分别填个人账号和密码。完全退出后重新打开 Codex。

需要默认告警邮箱时，在同一段配置下面加一行 `http_headers = { "X-XXL-Alarm-Email" = "alerts@example.com" }`，把示例邮箱换成自己的。[Codex MCP 配置说明](https://developers.openai.com/codex/mcp/)

</details>

创建任务时，任务指定的邮箱优先于默认邮箱。两者都没填就留空。修改已有任务时，不传邮箱会保留原值。

如果只有“命令”和“参数”两栏，请检查客户端是否支持远程 MCP 和自定义请求头。不要把 URL 当作命令运行。

### 第三步，新开一个对话试一下

保存配置并重新连接，把下面这句话发给 AI。

> 请使用 xxl-job，先列出我能访问的执行器组，再查第一个组的前 10 个任务。告诉我任务 ID、名称和是否启用。只查询，不修改。

**看到任务列表就接通了。** 返回空列表也可能是该组还没有任务。可以换一个你在后台确认有任务的组再试。

| 卡在哪里 | 先检查什么 |
| --- | --- |
| 看到 `status: ok`，但 AI 找不到工具 | 确认填进客户端的是 `/mcp`，服务已启用，保存后新开了对话 |
| AI 看得到工具，但提示登录失败 | 用同一账号登录 XXL-JOB 网页，检查两个请求头的名字、值和多余空格 |
| 提示没有权限 | 对照后台中自己能访问的组。涉及创建、修改、删除和执行的操作需要管理员账号 |

接下来可以试试[排查一次失败](docs/tools.md#排查一次失败)。**写入工具会直接提交**，建议用普通账号查询，并在客户端开启写入审批。

## 进一步了解

这是一个社区维护的预览项目。已用 XXL-JOB Admin 2.4.2 和 3.5.0 验证查询。支持 HTTP Basic Auth，详细权限和实测范围见下方文档。

[17 个工具和使用示例](docs/tools.md) · [版本兼容性](docs/compatibility.md) · [安全与运维](SECURITY.md) · [参与开发](CONTRIBUTING.md) · [变更记录](CHANGELOG.md)

## 开源许可

Copyright 2026 luzifylu

本项目采用 [Apache License 2.0](LICENSE) 开源许可。
