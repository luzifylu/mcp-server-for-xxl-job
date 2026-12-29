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

**公司已有 XXL-JOB 后台，管理员只需部署一次。** 你在自己的 AI 客户端里填好服务地址和个人账号，就能用对话查任务、看日志。这里的 MCP 服务负责把 AI 的请求发给 XXL-JOB。

| 我现在有什么？ | 接下来做什么？ |
| --- | --- |
| 同事发给我一个以 `/mcp` 结尾的地址 | [连接我的电脑](#成员接入)，不用下载本项目，也不用安装 Docker |
| 我只有平时登录 XXL-JOB 的网页地址 | 先向管理员索取 MCP 地址。可以直接复制下面这段话 |
| 我负责给大家开通服务 | [在服务器上部署](#管理员部署)，完成后把地址发给同事 |

> 我想用 AI 查 XXL-JOB 任务。请发我完整的 MCP 服务地址，并告诉我是否要先连公司 VPN。账号密码我自己填。

## 成员接入

准备好管理员发来的 **MCP 地址** 和你平时登录 **XXL-JOB 后台的账号密码**。如果公司要求先连 VPN，请先连接。

> [!WARNING]
> 本页的 HTTP 示例会明文传输密码。仅在隔离网络或加密 VPN 内使用。密码只填在可信客户端的设置里，不要发给 AI、同事或公开贴到 Issue。

### 第一步，看看地址能不能打开

假设管理员发给你的是 `http://192.0.2.10:8765/mcp`。把末尾的 `/mcp` **临时换成** `/healthz`，在浏览器打开。

| 地址 | 用在哪里 |
| --- | --- |
| `http://192.0.2.10:8765/healthz` | 浏览器里检查网络。看到 `{"status":"ok"}` 就继续 |
| `http://192.0.2.10:8765/mcp` | 下一步填进 AI 客户端，保留 `/mcp` |

`192.0.2.10` 是举例用的地址，请用管理员给你的实际地址。页面打不开时，先检查 VPN 和端口，不用改密码。

### 第二步，在 AI 客户端添加服务

在客户端设置里找到 **MCP**。看你面前是哪种输入方式，**只选一种**。

**有“添加远程服务”表单**，按下表填写。请求头（Headers）是成对填写的名称和值，左边的名称原样复制。

| 输入框 | 填什么 |
| --- | --- |
| 名称 | `xxl-job` |
| 连接类型 | `Streamable HTTP` |
| URL | 管理员发来的完整地址，末尾为 `/mcp` |
| 请求头 `X-XXL-User` | 你的 XXL-JOB 用户名 |
| 请求头 `X-XXL-Password` | 你的 XXL-JOB 密码 |
| 请求头 `X-XXL-Alarm-Email` | 选填。新建任务的默认告警邮箱，第一次使用可以不加 |

<details>
<summary><strong>看到 JSON 配置框？点这里复制配置</strong></summary>

把 `url` 整行中的示例地址换成实际地址。把 `<个人账号>` 和 `<个人密码>` 连同尖括号一起替换，保留双引号。邮箱留空即可。

```json
{
  "mcpServers": {
    "xxl-job": {
      "url": "http://192.0.2.10:8765/mcp",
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
url = "http://192.0.2.10:8765/mcp"
env_http_headers = { "X-XXL-User" = "XXL_USER", "X-XXL-Password" = "XXL_PASSWORD" }
```

替换 URL。这里的 `XXL_USER` 和 `XXL_PASSWORD` 是环境变量名，需在启动 Codex 的环境中设置。Windows 用户可以在开始菜单搜索“编辑账户的环境变量”，在“用户变量”中新建这两个变量，值分别填个人账号和密码。完全退出后重新打开 Codex。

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

到这里，成员的配置就完成了。接下来可以试试[排查一次失败](docs/tools.md#排查一次失败)。**写入工具会直接提交**，建议用普通账号查询，并在客户端开启写入审批。

## 管理员部署

这部分只需在服务器上操作一次。每个容器连接一套已有的 XXL-JOB 调度中心。成员各自登录，服务器上不需要配置共享账号或维护成员名单。

### 第一步，下载项目

在能访问调度中心的 Linux 服务器上打开终端，运行 `git --version` 和 `docker compose version`。两条命令都显示版本号后，执行以下命令。

```sh
git clone https://github.com/luzifylu/mcp-server-for-xxl-job.git
cd mcp-server-for-xxl-job
cp .env.example .env
```

最后一条命令会在当前目录创建配置文件 `.env`。已有配置时跳过复制，避免覆盖。

### 第二步，改两个地址

用文本编辑器打开 `.env`。如果服务器有 nano，可以运行 `nano .env`。下面假设调度中心在 `192.0.2.20`，运行 Docker 的服务器在 `192.0.2.10`。

```dotenv
XXL_JOB_ADMIN_URL=http://192.0.2.20:8080/xxl-job-admin
MCP_BIND_IP=192.0.2.10
MCP_PORT=8765
```

| 配置项 | 怎么填 |
| --- | --- |
| `XXL_JOB_ADMIN_URL` | 容器能访问的 XXL-JOB 后台根地址。保留实际路径，去掉登录页和问号后面的内容。容器里的 `127.0.0.1` 指向容器自身 |
| `MCP_BIND_IP` | 运行 Docker 的服务器内网 IP，只填 IP。默认的 `127.0.0.1` 只允许服务器本机连接 |
| `MCP_PORT` | 端口，通常保留 `8765`。如果改了，发给同事的地址也要一起改 |

使用 nano 时，按 Ctrl+O、回车保存，再按 Ctrl+X 退出。请在网络侧只放行需要使用的设备，不要把这个端口暴露到公网。

### 第三步，启动并把地址发给同事

在刚才的项目目录里运行以下两条命令。第一次需要下载镜像和依赖。

```sh
docker compose up -d --build --wait
docker compose ps
```

看到 `mcp` 一行显示 `healthy` 后，把下面这句话里的地址改成实际值，再发给同事。

> XXL-JOB MCP 已开通。请在公司内网使用 `http://192.0.2.10:8765/mcp`，按首页「成员接入」填写自己的 XXL-JOB 账号和密码。密码不用发给我。

请从一台成员电脑按[成员接入](#成员接入)完成第一次查询。健康检查只验证服务启动，查询成功才能确认调度中心地址和登录都正确。如果需要修正 `.env`，保存后运行 `docker compose up -d --force-recreate --wait`。

## 进一步了解

这是一个社区维护的预览项目。已用 XXL-JOB Admin 2.4.2 和 3.5.0 验证查询。支持 HTTP Basic Auth，详细权限和实测范围见下方文档。

[17 个工具和使用示例](docs/tools.md) · [版本兼容性](docs/compatibility.md) · [安全与运维](SECURITY.md) · [参与开发](CONTRIBUTING.md) · [变更记录](CHANGELOG.md)

## 开源许可

Copyright 2026 luzifylu

本项目采用 [Apache License 2.0](LICENSE) 开源许可。
