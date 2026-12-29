# XXL-JOB Admin 适配与验证

[返回使用指南](../README.md)

本项目面向原生表单登录的 XXL-JOB Admin。服务按登录结果选择接口和表单字段。版本号仅作参考，未对所有标签逐一验收。

| 操作 | 旧接口（2.4.x 代表） | 新接口（3.5.0 代表） |
| --- | --- | --- |
| 登录 | `/login` | `/auth/doLogin` |
| 新增执行器组 | `/jobgroup/save` | `/jobgroup/insert` |
| 新增任务 | `/jobinfo/add` | `/jobinfo/insert` |
| 删除任务或组 | `remove` 配合 `id` | `delete` 配合 `ids[]` |
| 启动与停止 | `id` | `ids[]` |
| 分页 | `start`、`length` | `offset`、`pagesize` |
| 任务描述与组名称 | `jobDesc`、`title` | `name` |
| 单个任务 | 从授权的 `/jobinfo/pageList` 分页查找 ID | 同左 |
| 保存现有脚本 | `/jobcode/save` | 同左 |

新增脚本任务时随任务提交源码。只使用 Admin 返回的新任务 ID，避免同名任务混淆。修改已有脚本时单独保存。任务运行模式不原地切换。配置与脚本保存是两次提交，失败时需检查已落库部分。

## 已验证范围

- 在真实 2.4.2 和 3.5.0 Admin 上，通过 Python MCP 客户端分别用自定义请求头和 Basic Auth 发现 17 个工具，查询执行器组、任务列表、任务详情、整体概况及单任务监控。仅使用实验室管理员账号读取。
- 2.4.1 尚未独立实测。1.x 不在适配范围。中间版本的路径与表单字段可能分别发生变化。
- 普通用户隔离、管理员写入、Cookie 复用及过期处置使用模拟响应测试。自定义发行版若改变管理员权限校验或任务页结构，应先做权限验收。分页扫描上限为每组或每次全局查询 100 页，每页 100 条。

## 开发验证

使用 Python 3.12，在项目根目录运行以下命令。

```sh
python -m pip install -r requirements.txt
python -m unittest discover -s tests -v
```

对已运行的服务做只读验收时，通过本机环境安全注入 `MCP_URL`、`XXL_USER`、`XXL_PASSWORD`，再执行 `python tests/smoke.py`。默认访问 `http://127.0.0.1:8765/mcp`。脚本不会输出凭据或任务正文。
