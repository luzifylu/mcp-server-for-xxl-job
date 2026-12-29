# 变更记录

## 未发布

- 支持单容器部署和 Streamable HTTP。团队成员使用自定义请求头或 Basic Auth 登录各自的 XXL-JOB 账号。
- 提供 17 个工具，覆盖执行器组、任务配置、调度、监控和执行日志。
- 创建任务时可从 `X-XXL-Alarm-Email` 读取默认告警邮箱，任务显式指定的邮箱优先。
- 适配两类 Admin 登录、分页和写入接口。[查看验证范围](docs/compatibility.md)。
