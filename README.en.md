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

This community project connects your AI client to an existing XXL-JOB dashboard. A team runs one container per Admin instance. Members use their own XXL-JOB accounts.

- **Have a URL ending in `/mcp`?** Follow [client setup](#client-setup). No Docker or Python installation is needed.
- **Only have the dashboard URL?** Ask your administrator for the team's MCP URL.
- **Setting this up for others?** Jump to [server setup](#server-setup).

> [!WARNING]
> HTTP sends passwords in clear text, including with Basic Auth. Use an isolated network or encrypted VPN. Enter credentials only in trusted client settings, never in chat.

## Client setup

### 1. Check the connection

Take the URL from your administrator, replace the final `/mcp` with `/healthz` and open it in your browser. Expect `{"status":"ok"}`. If it fails, check your VPN and the address. Use the original `/mcp` URL in your client.

### 2. Add a remote server

Open the MCP settings in your AI client. Choose **Streamable HTTP**, name the server `xxl-job` and use the address your team provided. Add these headers.

| Header | Value |
| --- | --- |
| `X-XXL-User` | Your XXL-JOB username |
| `X-XXL-Password` | Your XXL-JOB password |
| `X-XXL-Alarm-Email` | Optional default email for new jobs. A job-specific email takes precedence. |

<details>
<summary>My client uses JSON</summary>

Replace the example URL and account placeholders. Leave the email empty if unused. If you already have a `mcpServers` object, add just the `xxl-job` entry. Prefer a secret store when available.

```json
{
  "mcpServers": {
    "xxl-job": {
      "url": "http://192.0.2.10:8765/mcp",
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

Edit your personal `~/.codex/config.toml` (Windows: `%USERPROFILE%\.codex\config.toml`). Replace the example URL. Set the environment variables `XXL_USER` and `XXL_PASSWORD` in the environment that starts Codex, then restart it.

```toml
[mcp_servers.xxl-job]
url = "http://192.0.2.10:8765/mcp"
env_http_headers = { "X-XXL-User" = "XXL_USER", "X-XXL-Password" = "XXL_PASSWORD" }
```

[Codex MCP settings](https://developers.openai.com/codex/mcp/)

</details>

### 3. Test a read-only query

Save, reconnect and start a new conversation.

> Use xxl-job to list my executor groups and show the first ten jobs in the first group. Do not make changes.

A job list or an empty result confirms access. If tools appear but queries fail, check your dashboard login and the two required headers. Writes take effect immediately. Use a regular account for everyday queries and enable client approvals.

## Server setup

On a Linux server with Git and Docker Compose, run these commands once.

```sh
git clone https://github.com/luzifylu/mcp-server-for-xxl-job.git
cd mcp-server-for-xxl-job
cp .env.example .env
```

Edit `.env`. Replace the first address with the Admin root URL reachable from inside the container. Set the second to the Docker host's private IP. The default `127.0.0.1` only accepts local connections. Restrict access to trusted devices.

```dotenv
XXL_JOB_ADMIN_URL=http://192.0.2.20:8080/xxl-job-admin
MCP_BIND_IP=192.0.2.10
MCP_PORT=8765
```

Run the following commands from the same directory.

```sh
docker compose up -d --build --wait
docker compose ps
```

Once `mcp` shows `healthy`, share `http://192.0.2.10:8765/mcp` with the actual host and port. Have a member complete [client setup](#client-setup) to verify the Admin connection.

## Verification

Admin queries have been exercised against XXL-JOB 2.4.2 and 3.5.0. Write paths and regular-user isolation have mock coverage. Check the [verification matrix](docs/compatibility.md) before deploying.

[Contributing](CONTRIBUTING.md) · [Changelog](CHANGELOG.md) · [Issues](https://github.com/luzifylu/mcp-server-for-xxl-job/issues)

## License

Copyright 2026 luzifylu

Licensed under the [Apache License 2.0](LICENSE).
