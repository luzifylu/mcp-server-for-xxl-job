<div align="center">
  <img src="assets/mark.svg" width="80" height="80" alt="">
  <h1>MCP Server for XXL-JOB</h1>
  <p>Inspect XXL-JOB runs, read executor logs and manage schedules from an MCP client.</p>

[![CI](https://github.com/luzifylu/mcp-server-for-xxl-job/actions/workflows/test.yml/badge.svg?branch=main)](https://github.com/luzifylu/mcp-server-for-xxl-job/actions/workflows/test.yml)
[![Python 3.12](https://img.shields.io/badge/Python-3.12-3776AB?logo=python&logoColor=white)](Dockerfile)
[![Docker Compose](https://img.shields.io/badge/Docker-Compose-1676D2?logo=docker&logoColor=white)](docker-compose.yml)
[![License](https://img.shields.io/badge/License-Apache--2.0-167568)](LICENSE)

[简体中文](README.md) · [Tool reference](docs/tools.md) · [Compatibility](docs/compatibility.md) · [Security](SECURITY.md)
</div>

> Did the nightly reconciliation succeed? If it failed, check the log. Don't rerun it.

Connect an MCP client to an existing XXL-JOB Admin instance using your XXL-JOB account. Your client needs to support Streamable HTTP and custom headers.

- **Have the XXL-JOB dashboard URL?** [Run the server with Docker](#run-the-server-with-docker) on your computer or a server.
- **Already have an endpoint for this project ending in `/mcp`?** Skip Docker and go straight to [client setup](#client-setup).

## Run the server with Docker

Each container connects to one XXL-JOB Admin instance. Enter credentials in the client. With Git and Docker Compose installed, run these commands. Skip the last line if you already have a `.env` file.

```sh
git clone https://github.com/luzifylu/mcp-server-for-xxl-job.git
cd mcp-server-for-xxl-job
cp .env.example .env
```

Edit `.env`. For local use, only replace the first URL with the root URL of your dashboard, without the login page or query string. Use an address reachable from the container. Inside the container, `127.0.0.1` points to the container itself.

```dotenv
XXL_JOB_ADMIN_URL=http://192.0.2.20:8080/xxl-job-admin
MCP_BIND_IP=127.0.0.1
MCP_PORT=8765
```

To connect from another device, set `MCP_BIND_IP` to the Docker host's private IP and restrict access to trusted devices.

```sh
docker compose up -d --build --wait
docker compose ps
```

Once `mcp` shows `healthy`, connect your client. After editing `.env` later, run `docker compose up -d --force-recreate --wait` to apply changes.

## Client setup

> [!WARNING]
> HTTP sends passwords in clear text, including with Basic Auth. Keep the service local or use an isolated network or encrypted VPN. Enter credentials only in trusted client settings, never in chat.

### 1. Check the connection

The default local endpoint is `http://127.0.0.1:8765/mcp`. For a remote connection, use the actual host and port. Replace the final `/mcp` with `/healthz` in your browser. A response of `{"status":"ok"}` confirms the service is reachable. The query in step 3 verifies your dashboard login.

### 2. Add a remote server

Open the MCP settings in your AI client. Choose **Streamable HTTP**, name the server `xxl-job` and use the full URL ending in `/mcp`. Add these headers.

| Header | Value |
| --- | --- |
| `X-XXL-User` | Your XXL-JOB username |
| `X-XXL-Password` | Your XXL-JOB password |
| `X-XXL-Alarm-Email` | Optional default email for new jobs. A job-specific email takes precedence. |

<details>
<summary>My client uses JSON</summary>

Fill in your credentials. Change the URL if connecting remotely. Leave the email empty if unused. If you already have a `mcpServers` object, add just the `xxl-job` entry. Prefer a secret store when available.

```json
{
  "mcpServers": {
    "xxl-job": {
      "url": "http://127.0.0.1:8765/mcp",
      "headers": {
        "X-XXL-User": "<username>",
        "X-XXL-Password": "<password>",
        "X-XXL-Alarm-Email": ""
      }
    }
  }
}
```

</details>

<details>
<summary>I use Codex</summary>

Edit your personal `~/.codex/config.toml` (Windows: `%USERPROFILE%\.codex\config.toml`). Change the URL if connecting remotely. Set the environment variables `XXL_USER` and `XXL_PASSWORD` in the environment that starts Codex, then restart it.

```toml
[mcp_servers.xxl-job]
url = "http://127.0.0.1:8765/mcp"
env_http_headers = { "X-XXL-User" = "XXL_USER", "X-XXL-Password" = "XXL_PASSWORD" }
```

[Codex MCP settings](https://developers.openai.com/codex/mcp/)

</details>

### 3. Test a read-only query

Save, reconnect and start a new conversation.

> Use xxl-job to list my executor groups and show the first ten jobs in the first group. Do not make changes.

A job list or an empty result confirms access. If tools appear but queries fail, check your dashboard login and the two required headers. Writes take effect immediately. Use a regular account for everyday queries and enable client approvals.

## Verification

Admin queries have been exercised against XXL-JOB 2.4.2 and 3.5.0. Write paths and regular-user isolation have mock coverage. Check the [verification matrix](docs/compatibility.md) before deploying.

[Contributing](CONTRIBUTING.md) · [Changelog](CHANGELOG.md) · [Issues](https://github.com/luzifylu/mcp-server-for-xxl-job/issues)

## License

Copyright 2026 luzifylu

Licensed under the [Apache License 2.0](LICENSE).
