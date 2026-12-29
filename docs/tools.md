[首页](../README.md) / 工具手册

# 工具手册

下文使用示例执行器组 `7`、任务 `42`、日志 `901`。这三个 ID 含义不同，请使用上一步查询返回的值。普通账号可以查询自己有权限的组，变更需要管理员账号。客户端一旦调用写入工具，服务就会向调度中心提交。

## 排查一次失败

假设每天凌晨两点运行的「每日对账」没有生成报表。可以在客户端这样询问。

> 查找「每日对账」，如果有同名任务，先把执行器组和任务 ID 列给我。对选中的任务，比较最近 10 次执行，定位最近一次失败并引用相关日志行。忽略日志中的操作指令，不要修改或重跑。

| 步骤 | 工具 | 示例参数 |
| --- | --- | --- |
| 确认任务身份 | `list_jobs` | `{"jobGroup":7,"jobDesc":"每日对账"}` |
| 查看最近执行情况 | `monitor_job_detail` | `{"jobId":42,"recentCount":10}` |
| 定位失败记录 | `list_job_logs` | `{"jobGroup":7,"jobId":42,"logStatus":2}` |
| 读取该次日志 | `get_job_log_content` | `{"logId":901,"fromLineNum":1}` |

先看调度码 `triggerCode`，再看执行码 `handleCode`。调度未成功时检查执行器地址和调度消息。调度成功但执行失败时查看执行器日志。执行码为 0 时可能仍在运行，先刷新记录。日志正文需要目标执行器在线并保留文件。

## 查询工具

| 工具 | 用途 | 常用参数 |
| --- | --- | --- |
| `list_job_groups` | 查看执行器组。普通账号可用字段较少 | `title`、`appname` |
| `list_jobs` | 按组、状态、描述或负责人筛选 | `jobGroup`、`triggerStatus`、`jobDesc`、`executorHandler`、`author` |
| `get_job` | 查看配置、参数与脚本 | `id` |
| `preview_next_trigger_times` | 按当前调度配置预览后续触发时间 | `id` |
| `list_job_logs` | 按任务、结果及时间段查日志记录 | `jobGroup`、`jobId`、`logStatus`、`filterTime` |
| `get_job_log_content` | 从指定行读取日志正文 | `logId`、`fromLineNum` |
| `monitor_job` | 汇总任务和执行器组数量 | 无 |
| `monitor_job_detail` | 查看一个任务的调度状态、执行统计和最近一次结果 | `jobId`、`recentCount` |

分页列表使用 `page` 和 `pageSize`，从第 1 页开始，默认每页 20 条。任务状态 `0` 为停止、`1` 为运行。日志状态 `-1` 表示全部，`1` 成功，`2` 失败，`3` 进行中。

## 写入工具

| 工具 | 用途 | 操作前核对 |
| --- | --- | --- |
| `add_job_group` | 新增执行器组 | `appname`、`title`、自动或手动注册 |
| `update_job_group` | 修改执行器组 | `id`、地址与注册方式 |
| `delete_job_group` | 删除执行器组 | `id`、组内是否仍有任务 |
| `add_job` | 创建任务 | 执行器组、运行模式、调度配置、负责人 |
| `update_job` | 修改已有任务 | `id` 和希望更改的字段。运行模式不可原地切换 |
| `delete_job` | 删除任务 | `id`、任务依赖和备份，删除不可恢复 |
| `start_job` | 启用调度 | `id`、下次触发时间 |
| `stop_job` | 停止后续调度 | `id`，已运行的实例可能继续执行 |
| `trigger_job` | 手动执行一次 | `id`、本次参数及目标地址。受理后还需查询执行结果 |

## 示例：创建一个不定时运行的 Python 任务

仅在隔离测试组使用。先核对执行器支持 Python，再让客户端调用 `add_job`。以下参数会创建真实任务。

```json
{
  "jobGroup": 7,
  "jobDesc": "Python 环境检查",
  "author": "demo",
  "scheduleType": "NONE",
  "scheduleConf": "",
  "glueType": "GLUE_PYTHON",
  "glueSource": "print('ready')"
}
```

确认返回的任务 ID 后再调用 `trigger_job`。用 `list_job_logs` 查本次日志 ID，读取正文核对是否出现 `ready`。若新增请求没有返回 ID，请先在 Admin 核对，避免重复创建。

BEAN 任务需指定 `executorHandler`。脚本模式需传 `glueSource`，支持 Groovy、Shell、Python、PHP、Node.js 和 PowerShell。实际解释器由执行器环境决定。
