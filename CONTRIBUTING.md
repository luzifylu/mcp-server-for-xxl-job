# 参与开发

欢迎提交版本兼容问题、工具改进和文档修正。提交前请先搜索已有 Issue。涉及凭证、授权或敏感数据的问题按[安全说明](SECURITY.md)处理。

## 在本地验证

使用 Python 3.12，在项目根目录执行以下命令。测试使用模拟 Admin，无需真实账号。

```sh
python -m venv .venv
# Linux / macOS
source .venv/bin/activate
# Windows PowerShell 可改用 .venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python -m unittest discover -s tests -v
```

调试时设置 `XXL_JOB_ADMIN_URL` 和 `MCP_HOST=127.0.0.1`，运行 `python -m app.main`。应用默认监听 8765。源码运行需自行设置进程环境变量，Compose 项目中的 `.env` 用于容器部署。

## 提交前检查

1. 用最小的模拟数据复现问题，补充回归测试。不要提交实际账号、环境地址、脚本正文或生产日志。
2. 修改工具时同步更新[工具手册](docs/tools.md)。版本适配变更请区分模拟测试与[真实 Admin 验证](docs/compatibility.md)。
3. 在 PR 中说明影响范围、验证命令与结果。涉及写入时，说明超时后如何核对结果，避免重复提交。
