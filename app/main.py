"""xxl-job-mcp：多用户 XXL-JOB MCP 服务（Streamable HTTP）。

团队成员用 Basic Auth 携带自己的 xxl-job 账号密码接入，
权限完全复用 xxl-job 自身的角色体系，本服务不建用户库。
"""

from __future__ import annotations

import asyncio
import base64
import binascii
import os
from functools import wraps
from typing import Any

from mcp.server.fastmcp import Context, FastMCP
from starlette.responses import JSONResponse

from .client import (
    XxlJobClient,
    XxlJobError,
    parse_trigger_time_xml,
)

ADMIN_URL = os.environ.get("XXL_JOB_ADMIN_URL", "http://127.0.0.1:8080/xxl-job-admin")
HOST = os.environ.get("MCP_HOST", "0.0.0.0")
PORT = int(os.environ.get("MCP_PORT", "8765"))

mcp = FastMCP(
    "xxl-job",
    host=HOST,
    port=PORT,
    streamable_http_path="/mcp",
    stateless_http=True,
    json_response=True,
    log_level="WARNING",
)


@mcp.custom_route("/healthz", methods=["GET"])
async def health(request):
    return JSONResponse({"status": "ok"})


def tool(fn):
    """在工作线程执行同步 HTTP 请求，避免阻塞其他用户的 MCP 会话。"""

    @wraps(fn)
    async def invoke(*args, **kwargs):
        return await asyncio.to_thread(fn, *args, **kwargs)

    mcp.tool()(invoke)
    return fn


# ---------- 认证 ----------


def _client(ctx: Context) -> XxlJobClient:
    """优先读取明文 Header（X-XXL-User / X-XXL-Password），兼容 Authorization: Basic。"""
    request = ctx.request_context.request
    user = request.headers.get("x-xxl-user", "").strip()
    password = request.headers.get("x-xxl-password", "")
    if user and password:
        return XxlJobClient(ADMIN_URL, user, password)
    raw = request.headers.get("authorization", "")
    if raw.lower().startswith("basic "):
        try:
            decoded = base64.b64decode(raw[6:].strip(), validate=True).decode("utf-8")
        except (binascii.Error, UnicodeDecodeError) as exc:
            raise XxlJobError("Authorization 头不是合法的 Basic 编码") from exc
        user, sep, password = decoded.partition(":")
        if sep and user and password:
            return XxlJobClient(ADMIN_URL, user, password)
    raise XxlJobError(
        "缺少认证信息。请在 MCP 客户端配置两个请求头：X-XXL-User 填 xxl-job 账号，X-XXL-Password 填密码"
    )


def _alarm_email(ctx: Context) -> str:
    """读取客户端配置的默认告警邮箱 Header（X-XXL-Alarm-Email），未配置返回空串。"""
    request = ctx.request_context.request
    return request.headers.get("x-xxl-alarm-email", "").strip()


# ---------- 执行器组 ----------


@tool
def list_job_groups(
    page: int = 1,
    pageSize: int = 20,
    appname: str = "",
    title: str = "",
    ctx: Context = None,
) -> dict[str, Any]:
    """分页查询 XXL-JOB 执行器组（执行器）列表，返回 id、AppName、名称、注册方式、在线机器地址等信息。新增任务前通常需要先查执行器组 id。"""
    return _groups(_client(ctx), page, pageSize, appname, title)


def _groups(client, page, size, appname="", title=""):
    if not client.admin():
        if appname:
            raise XxlJobError("普通账号只能按执行器组名称筛选")
        records = [
            {"id": i, "title": name, "online": None}
            for i, name in client.visible_groups().items()
            if title in name
        ]
        return _slice(records, page, size)
    result = client.page("/jobgroup/pageList", page, size, appname=appname, title=title)
    for group in result["records"]:
        group["online"] = bool(group.get("registryList") or group.get("addressList"))
    return result


def _slice(records, page, size):
    if page < 1 or not 1 <= size <= 1000:
        raise XxlJobError("页码或每页数量无效")
    return {
        "total": len(records),
        "page": page,
        "pageSize": size,
        "records": records[(page - 1) * size : page * size],
    }


def _group_data(
    appname: str, title: str, addressType: int, addressList: str
) -> dict[str, Any]:
    """执行器组新增/更新的公共表单字段。"""
    return {
        "appname": appname.strip(),
        "title": title.strip(),
        "addressType": addressType,
        "addressList": addressList.strip(),
    }


@tool
def add_job_group(
    appname: str,
    title: str,
    addressType: int = 0,
    addressList: str = "",
    ctx: Context = None,
) -> str:
    """新增 XXL-JOB 执行器组。addressType: 0=自动注册（addressList 留空），1=手动录入（addressList 填逗号分隔的执行器地址）。appname 仅允许小写字母、数字、下划线和点。需要管理员账号权限。"""
    _client(ctx).request_ok(
        "/jobgroup/save", _group_data(appname, title, addressType, addressList)
    )
    return f"执行器组 {appname} 新增成功"


@tool
def update_job_group(
    id: int,
    appname: str | None = None,
    title: str | None = None,
    addressType: int | None = None,
    addressList: str | None = None,
    ctx: Context = None,
) -> str:
    """修改执行器组，自动保留未指定字段。"""
    client = _client(ctx)
    if not client.admin():
        raise XxlJobError("需要管理员权限")
    row = next(
        (
            g
            for g in client.rows("/jobgroup/pageList", appname="", title="")
            if g["id"] == id
        ),
        None,
    )
    if not row:
        raise XxlJobError("执行器组不存在")
    data = {
        k: v if v is not None else row.get(k) or ""
        for k, v in {
            "appname": appname,
            "title": title,
            "addressType": addressType,
            "addressList": addressList,
        }.items()
    }
    data["addressType"] = int(data["addressType"] or 0)
    if not data["addressType"]:
        data["addressList"] = ""
    client.request_ok("/jobgroup/update", {"id": id, **data})
    return f"执行器组 {id} 更新成功"


@tool
def delete_job_group(id: int, ctx: Context = None) -> str:
    """删除 XXL-JOB 执行器组（不可恢复；组下挂有任务时 xxl-job 会拒绝删除）。需要管理员账号权限。"""
    _client(ctx).request_ok("/jobgroup/remove", {"id": id})
    return f"执行器组 {id} 已删除"


# ---------- 任务管理 ----------


@tool
def list_jobs(
    page: int = 1,
    pageSize: int = 20,
    jobGroup: int | None = None,
    triggerStatus: int | None = None,
    jobDesc: str = "",
    executorHandler: str = "",
    author: str = "",
    ctx: Context = None,
) -> dict[str, Any]:
    """分页查询 XXL-JOB 任务列表，支持按执行器组、调度状态（0=停止/1=运行中）、任务描述、JobHandler、负责人过滤。"""
    client = _client(ctx)
    return _jobs(
        client,
        page,
        pageSize,
        jobGroup,
        triggerStatus,
        jobDesc,
        executorHandler,
        author,
    )


def _filters(group, status=None, desc="", handler="", author=""):
    return {
        "jobGroup": group,
        "triggerStatus": status if status is not None else -1,
        "jobDesc": desc,
        "executorHandler": handler,
        "author": author,
    }


def _jobs(client, page, size, group=None, status=None, desc="", handler="", author=""):
    if group is not None and group != -1:
        client.check_group(group)
    elif client.admin():
        group = -1
    else:
        rows = [
            r
            for gid in client.visible_groups()
            for r in client.rows(
                "/jobinfo/pageList", **_filters(gid, status, desc, handler, author)
            )
            if r.get("jobGroup") == gid
        ]
        return _slice(rows, page, size)
    result = client.page(
        "/jobinfo/pageList",
        page,
        size,
        **_filters(group, status, desc, handler, author),
    )
    if group != -1 and any(r.get("jobGroup") != group for r in result["records"]):
        raise XxlJobError("返回的执行器组与请求不符")
    return result


def _get_job_content(client: XxlJobClient, job_id: int) -> dict[str, Any]:
    groups = [-1] if client.admin() else client.visible_groups()
    for gid in groups:
        for job in client.rows("/jobinfo/pageList", **_filters(gid)):
            if job.get("id") == job_id and (gid == -1 or job.get("jobGroup") == gid):
                return job
    raise XxlJobError(f"任务 {job_id} 不存在或无权限查看")


@tool
def get_job(id: int, ctx: Context = None) -> dict[str, Any]:
    """按任务 id 查询 XXL-JOB 任务完整配置（含 Cron、路由策略、阻塞策略、执行参数等）。"""
    return _get_job_content(_client(ctx), id)


GLUE_TYPES = (
    "BEAN",
    "GLUE_GROOVY",
    "GLUE_SHELL",
    "GLUE_PYTHON",
    "GLUE_PHP",
    "GLUE_NODEJS",
    "GLUE_POWERSHELL",
)


@tool
def add_job(
    jobGroup: int,
    jobDesc: str,
    scheduleConf: str,
    author: str,
    glueType: str = "BEAN",
    glueSource: str = "",
    executorHandler: str = "",
    scheduleType: str = "CRON",
    executorParam: str = "",
    executorRouteStrategy: str = "FIRST",
    misfireStrategy: str = "DO_NOTHING",
    executorBlockStrategy: str = "SERIAL_EXECUTION",
    executorTimeout: int = 0,
    executorFailRetryCount: int = 0,
    alarmEmail: str = "",
    childJobId: int | None = None,
    ctx: Context = None,
) -> str:
    """新增 XXL-JOB 任务。glueType 可选 BEAN（默认，executorHandler 必填）或 GLUE 模式（GLUE_PYTHON/GLUE_SHELL/GLUE_GROOVY/GLUE_PHP/GLUE_NODEJS/GLUE_POWERSHELL，glueSource 必填，脚本存调度中心）。scheduleType 可选 CRON/FIX_RATE/FIX_DELAY（默认 CRON），scheduleConf 填对应表达式（如 CRON 填 '0 0 2 * * ?'）。alarmEmail 未传时自动取客户端配置的 X-XXL-Alarm-Email 请求头。"""
    if glueType not in GLUE_TYPES:
        raise XxlJobError(
            f"不支持的运行模式 glueType={glueType}，可选：{', '.join(GLUE_TYPES)}"
        )
    if glueType != "BEAN" and not glueSource.strip():
        raise XxlJobError(f"GLUE 模式任务（{glueType}）必须提供 glueSource 脚本内容")
    if glueType == "BEAN" and not executorHandler.strip():
        raise XxlJobError("BEAN 任务需要 executorHandler")
    if not alarmEmail.strip():
        alarmEmail = _alarm_email(ctx)
    client = _client(ctx)
    data = {
        "jobGroup": jobGroup,
        "jobDesc": jobDesc,
        "author": author,
        "scheduleType": scheduleType,
        "scheduleConf": scheduleConf,
        "glueType": glueType,
        "glueSource": glueSource,
        "executorHandler": executorHandler if glueType == "BEAN" else "",
        "executorParam": executorParam,
        "executorRouteStrategy": executorRouteStrategy,
        "misfireStrategy": misfireStrategy,
        "executorBlockStrategy": executorBlockStrategy,
        "executorTimeout": executorTimeout,
        "executorFailRetryCount": executorFailRetryCount,
        "alarmEmail": alarmEmail,
        "childJobId": childJobId if childJobId is not None else "",
    }
    result = client.request_ok("/jobinfo/add", data)
    created = result.get("content")
    return (
        f"任务已新增，id={created}"
        if created
        else "已提交，请在 Admin 核对新任务 ID 和脚本"
    )


@tool
def update_job(
    id: int,
    jobDesc: str = "",
    scheduleConf: str | None = None,
    executorHandler: str = "",
    executorParam: str | None = None,
    scheduleType: str = "",
    executorRouteStrategy: str = "",
    misfireStrategy: str = "",
    executorBlockStrategy: str = "",
    executorTimeout: int | None = None,
    executorFailRetryCount: int | None = None,
    alarmEmail: str | None = None,
    childJobId: int | None = None,
    author: str = "",
    glueType: str = "",
    glueSource: str = "",
    ctx: Context = None,
) -> str:
    """只修改传入的任务字段。脚本单独保存，运行模式不可原地切换。"""
    client = _client(ctx)
    job = _get_job_content(client, id)
    target_glue = job["glueType"]
    if glueType and glueType != target_glue:
        raise XxlJobError("请新建任务切换运行模式")
    if glueSource.strip() and target_glue == "BEAN":
        raise XxlJobError("BEAN 任务不接受脚本")
    payload = {
        "id": id,
        "jobGroup": job.get("jobGroup"),
        "jobDesc": jobDesc or job.get("jobDesc") or "",
        "author": author or job.get("author") or "",
        "scheduleType": scheduleType or job.get("scheduleType") or "CRON",
        "scheduleConf": scheduleConf
        if scheduleConf is not None
        else job.get("scheduleConf") or "",
        "glueType": target_glue,
        "executorHandler": (executorHandler or job.get("executorHandler") or "")
        if target_glue == "BEAN"
        else "",
        "executorParam": executorParam
        if executorParam is not None
        else job.get("executorParam") or "",
        "executorRouteStrategy": executorRouteStrategy
        or job.get("executorRouteStrategy")
        or "FIRST",
        "misfireStrategy": misfireStrategy
        or job.get("misfireStrategy")
        or "DO_NOTHING",
        "executorBlockStrategy": executorBlockStrategy
        or job.get("executorBlockStrategy")
        or "SERIAL_EXECUTION",
        "executorTimeout": executorTimeout
        if executorTimeout is not None
        else (job.get("executorTimeout") or 0),
        "executorFailRetryCount": executorFailRetryCount
        if executorFailRetryCount is not None
        else (job.get("executorFailRetryCount") or 0),
        "alarmEmail": alarmEmail
        if alarmEmail is not None
        else job.get("alarmEmail") or "",
        "childJobId": childJobId
        if childJobId is not None
        else (job.get("childJobId") or ""),
    }
    changed = any(
        value != (job.get(k) if job.get(k) is not None else "")
        for k, value in payload.items()
    )
    if changed:
        client.request_ok("/jobinfo/update", payload)
    if glueSource.strip():
        try:
            client.request_ok(
                "/jobcode/save",
                {"id": id, "glueSource": glueSource, "glueRemark": "updated via mcp"},
            )
        except XxlJobError:
            if changed:
                raise XxlJobError("任务配置已修改，脚本保存未确认，请核对") from None
            raise
    return f"任务 {id} 更新成功" if changed or glueSource.strip() else "配置未变化"


@tool
def delete_job(id: int, ctx: Context = None) -> str:
    """删除 XXL-JOB 任务（不可恢复，删除前建议确认任务 id）。"""
    _client(ctx).request_ok("/jobinfo/remove", {"id": id})
    return f"任务 {id} 已删除"


@tool
def start_job(id: int, ctx: Context = None) -> str:
    """启动（恢复调度）指定 XXL-JOB 任务。"""
    _client(ctx).request_ok("/jobinfo/start", {"id": id})
    return f"任务 {id} 已启动"


@tool
def stop_job(id: int, ctx: Context = None) -> str:
    """停止（暂停调度）指定 XXL-JOB 任务。"""
    _client(ctx).request_ok("/jobinfo/stop", {"id": id})
    return f"任务 {id} 已停止"


@tool
def trigger_job(
    id: int, executorParam: str = "", addressList: str = "", ctx: Context = None
) -> str:
    """手动触发一次 XXL-JOB 任务执行。executorParam 为本次执行的任务参数（覆盖默认参数），addressList 留空则按路由策略选择执行器。"""
    _client(ctx).request_ok(
        "/jobinfo/trigger",
        {"id": id, "executorParam": executorParam, "addressList": addressList},
    )
    return f"任务 {id} 触发请求已受理"


# ---------- 日志 ----------


@tool
def list_job_logs(
    jobGroup: int,
    jobId: int | None = None,
    logStatus: int = -1,
    filterTime: str = "",
    page: int = 1,
    pageSize: int = 20,
    ctx: Context = None,
) -> dict[str, Any]:
    """分页查询 XXL-JOB 调度日志。logStatus: -1=全部，1=成功，2=失败，3=进行中；filterTime 格式 'yyyy-MM-dd HH:mm:ss,yyyy-MM-dd HH:mm:ss'。"""
    client = _client(ctx)
    client.check_group(jobGroup)
    return _logs(client, jobGroup, jobId, page, pageSize, logStatus, filterTime)


def _logs(client, group, job, page, size, status=-1, period=""):
    result = client.page(
        "/joblog/pageList",
        page,
        size,
        jobGroup=group,
        jobId=job or 0,
        logStatus=status,
        filterTime=period.replace(",", " - "),
    )
    if any(
        r.get("jobGroup", group) != group or (job and r.get("jobId") != job)
        for r in result["records"]
    ):
        raise XxlJobError("日志归属不符")
    return result


@tool
def get_job_log_content(
    logId: int, fromLineNum: int = 1, ctx: Context = None
) -> dict[str, Any]:
    """读取执行日志内容（滚动分页）。fromLineNum 为起始行号；返回 isEnd 标识是否到末尾，末尾时回传末尾行号继续读取即可。"""
    client = _client(ctx)
    if not client.admin():
        authorized = any(
            r.get("id") == logId and r.get("jobGroup") == gid
            for gid in client.visible_groups()
            for r in client.rows(
                "/joblog/pageList", jobGroup=gid, jobId=0, filterTime="", logStatus=-1
            )
        )
        if not authorized:
            raise XxlJobError("无法确认日志归属")
    body = client.request_ok(
        "/joblog/logDetailCat", {"logId": logId, "fromLineNum": fromLineNum}
    )
    return body.get("content") or {}


# ---------- 其他 ----------


@tool
def preview_next_trigger_times(id: int, ctx: Context = None) -> list[str]:
    """预览指定任务接下来 5 次调度触发时间（读取任务当前 Cron/频率配置计算）。"""
    client = _client(ctx)
    job = _get_job_content(client, id)
    body = client.request_ok(
        "/jobinfo/nextTriggerTime",
        {
            "scheduleType": job.get("scheduleType") or "CRON",
            "scheduleConf": job.get("scheduleConf") or "",
        },
    )
    return parse_trigger_time_xml(body.get("content") or "")


@tool
def monitor_job(ctx: Context = None) -> dict[str, Any]:
    """调度中心运行概况：全量任务数、运行中任务数、执行器组数量、在线执行器数量。"""
    client = _client(ctx)
    jobs = _jobs(client, 1, 1)
    running = _jobs(client, 1, 1, status=1)
    groups = _groups(client, 1, 100)
    records = groups["records"]
    for page in range(2, (groups["total"] + 99) // 100 + 1):
        records.extend(_groups(client, page, 100)["records"])
    return {
        "jobTotal": jobs["total"],
        "jobRunning": running["total"],
        "jobGroupTotal": groups["total"],
        "jobGroupOnline": sum(bool(g["online"]) for g in records)
        if client.admin()
        else None,
    }


def _log_summary(log: dict) -> dict[str, Any]:
    """调度日志单条摘要，错误信息截断到 500 字符。"""
    return {
        "logId": log.get("id"),
        "triggerTime": log.get("triggerTime"),
        "triggerCode": log.get("triggerCode"),
        "triggerMsg": (log.get("triggerMsg") or "")[:500],
        "handleTime": log.get("handleTime"),
        "handleCode": log.get("handleCode"),
        "handleMsg": (log.get("handleMsg") or "")[:500],
        "executorAddress": log.get("executorAddress"),
        "executorParam": log.get("executorParam"),
    }


@tool
def monitor_job_detail(
    jobId: int, recentCount: int = 10, ctx: Context = None
) -> dict[str, Any]:
    """单任务执行监测：调度状态与配置、最近 N 次执行的成功/失败/进行中统计、最近一次执行详情（触发时间、执行结果、耗时、执行器地址、失败信息摘要）及下次预计触发时间。日常巡检和排障的入口工具；需要逐条翻看日志明细时再用 list_job_logs / get_job_log_content。时间格式随 Admin 版本变化。"""
    client = _client(ctx)
    job = _get_job_content(client, jobId)
    logs = _logs(client, job["jobGroup"], jobId, 1, recentCount)["records"]
    stats = {"success": 0, "fail": 0, "running": 0, "other": 0}
    for log in logs:
        code = log.get("handleCode")
        if code == 200:
            stats["success"] += 1
        elif code == 500:
            stats["fail"] += 1
        elif code == 0:
            stats["running"] += 1
        else:
            stats["other"] += 1
    return {
        "jobId": jobId,
        "jobDesc": job.get("jobDesc"),
        "triggerStatus": job.get("triggerStatus"),  # 1=运行中 0=停止
        "scheduleType": job.get("scheduleType"),
        "scheduleConf": job.get("scheduleConf"),
        "executorHandler": job.get("executorHandler"),
        "author": job.get("author"),
        "nextTriggerTime": job.get("triggerNextTime"),
        "recentStats": {"count": len(logs), **stats},
        "latest": _log_summary(logs[0]) if logs else None,
    }


if __name__ == "__main__":
    mcp.run(transport="streamable-http")
