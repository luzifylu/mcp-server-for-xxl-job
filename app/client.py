"""XXL-JOB Admin 表单登录、权限检查与版本适配。"""

from __future__ import annotations

import hashlib
import hmac
import json
import secrets
import threading
import time
import xml.etree.ElementTree as ET
from collections import OrderedDict
from html.parser import HTMLParser

import httpx


class XxlJobError(Exception):
    """只返回可公开的错误，避免泄露请求头和响应正文。"""


class GroupSelect(HTMLParser):
    """普通用户从任务管理页的授权下拉框读取可见组。"""

    def __init__(self):
        super().__init__()
        self.groups = {}
        self.selected = False
        self.current = None

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == "select":
            self.selected = "jobGroup" in (a.get("name"), a.get("id"))
        if self.selected and tag == "option":
            value = a.get("value") or ""
            self.current = int(value) if value.isdecimal() and int(value) > 0 else None
            if self.current:
                self.groups[self.current] = ""

    def handle_data(self, data):
        if self.current:
            self.groups[self.current] += data.strip()

    def handle_endtag(self, tag):
        if tag in ("select", "option"):
            self.current = None
        if tag == "select":
            self.selected = False


_TTL = 25 * 60
_key = secrets.token_bytes(32)
_cache = OrderedDict()
_lock = threading.Lock()
_login_locks = [threading.Lock() for _ in range(32)]


def parse_page(body: dict, page: int, page_size: int) -> dict:
    data = body.get("data")
    payload = data if isinstance(data, dict) else body
    records = payload.get("data")
    total = payload.get(
        "total", payload.get("recordsFiltered", payload.get("recordsTotal"))
    )
    if (
        not isinstance(records, list)
        or not isinstance(total, int)
        or not all(isinstance(r, dict) for r in records)
    ):
        raise XxlJobError("分页响应异常，请检查版本和访问权限")
    return {"total": total, "page": page, "pageSize": page_size, "records": records}


def parse_trigger_time_xml(value):
    if isinstance(value, list):
        return [str(v) for v in value]
    if not value:
        return []
    try:
        return [
            e.text.strip()
            for e in ET.fromstring(value).iter()
            if e.text and e.text.strip()
        ]
    except ET.ParseError:
        return value.splitlines()


class XxlJobClient:
    def __init__(self, base_url, user, password, timeout=15):
        self.url = base_url.rstrip("/")
        self.user = user
        self.password = password
        self.timeout = timeout
        self.key = hmac.digest(
            _key, json.dumps([self.url, user, password]).encode(), hashlib.sha256
        )
        self.session = None
        self._admin = None
        self._groups = None

    def _post(self, path, data, cookies=None):
        try:
            return httpx.post(
                self.url + path,
                data=data,
                cookies=cookies,
                headers={
                    "X-Requested-With": "XMLHttpRequest",
                    "Accept": "application/json",
                },
                timeout=self.timeout,
                follow_redirects=False,
                trust_env=False,
            )
        except httpx.HTTPError:
            raise XxlJobError("调度中心连接异常，若调用写操作请先核对结果") from None

    def _login(self):
        for modern, path in [(True, "/auth/doLogin"), (False, "/login")]:
            resp = self._post(path, {"userName": self.user, "password": self.password})
            if modern and (resp.is_redirect or resp.status_code in (404, 405)):
                continue
            try:
                body = resp.json()
            except ValueError:
                body = {}
            if (
                not resp.is_success
                or not isinstance(body, dict)
                or body.get("code") != 200
                or not resp.cookies
            ):
                raise XxlJobError("登录失败，请检查 Admin 地址、用户名和密码")
            return (time.monotonic() + _TTL, modern, resp.cookies)
        raise XxlJobError("未识别 Admin 登录接口")

    def ensure_login(self):
        with _login_locks[self.key[0] % len(_login_locks)]:
            with _lock:
                now = time.monotonic()
                while _cache and next(iter(_cache.values()))[0] <= now:
                    _cache.popitem(last=False)
                self.session = _cache.get(self.key)
            if not self.session:
                self.session = self._login()
                with _lock:
                    _cache[self.key] = self.session
                    if len(_cache) > 256:
                        _cache.popitem(last=False)

    def _invalidate(self):
        with _lock:
            if _cache.get(self.key) is self.session:
                del _cache[self.key]
        self.session = None
        self._admin = None
        self._groups = None

    def request(self, path, data=None, *, write=False):
        if write and not self.admin():
            raise XxlJobError("变更操作需要 XXL-JOB 管理员账号")
        for attempt in range(2):
            self.ensure_login()
            modern = self.session[1]
            route = path
            form = dict(data or {})
            if modern:
                route = {
                    "/jobinfo/add": "/jobinfo/insert",
                    "/jobgroup/save": "/jobgroup/insert",
                    "/jobinfo/remove": "/jobinfo/delete",
                    "/jobgroup/remove": "/jobgroup/delete",
                }.get(path, path)
                if path in (
                    "/jobinfo/remove",
                    "/jobgroup/remove",
                    "/jobinfo/start",
                    "/jobinfo/stop",
                ):
                    form["ids[]"] = form.pop("id")
                for old, new in (
                    ("start", "offset"),
                    ("length", "pagesize"),
                    ("jobDesc", "name"),
                    ("title", "name"),
                ):
                    if old in form:
                        form[new] = form.pop(old)
            resp = self._post(route, form, self.session[2])
            if resp.is_redirect or resp.status_code == 401:
                self._invalidate()
                if not write and not attempt:
                    continue
                raise XxlJobError("会话失效，请先核对操作结果")
            if not resp.is_success:
                raise XxlJobError(
                    f"Admin 返回 HTTP {resp.status_code}，写操作请先核对结果"
                )
            try:
                body = resp.json()
            except ValueError:
                raise XxlJobError(
                    "Admin 响应非 JSON，请检查账号权限和服务地址"
                ) from None
            if not isinstance(body, dict) or body.get("code", 200) != 200:
                raise XxlJobError(f"Admin 拒绝 {path}，请检查权限和参数")
            if modern and not path.endswith("/pageList"):
                body["content"] = body.get("data")
            return body

    def request_ok(self, path, data=None):
        write = path not in ("/joblog/logDetailCat", "/jobinfo/nextTriggerTime")
        body = self.request(path, data, write=write)
        if body.get("code") != 200:
            raise XxlJobError(f"{path} 结果未知，请在 Admin 核对")
        return body

    def admin(self):
        # 两个版本的执行器管理列表均要求管理员角色。
        if self._admin is None:
            self.ensure_login()
            try:
                self.page("/jobgroup/pageList", 1, 1, appname="", title="")
                self._admin = True
            except XxlJobError:
                self._admin = False
        return self._admin

    def visible_groups(self):
        if self._groups is None:
            self.ensure_login()
            resp = self._post("/jobinfo", {}, self.session[2])
            parser = GroupSelect()
            if resp.is_success:
                parser.feed(resp.text)
            if not parser.groups:
                raise XxlJobError("无法确认可见执行器组，请核对账号权限")
            self._groups = parser.groups
        return self._groups

    def check_group(self, group):
        if not self.admin() and group not in self.visible_groups():
            raise XxlJobError("无权访问该执行器组")

    def page(self, path, page, size, **filters):
        if page < 1 or not 1 <= size <= 1000:
            raise XxlJobError("页码从 1 开始，每页 1 至 1000 条")
        body = self.request(
            path, {"start": (page - 1) * size, "length": size, **filters}
        )
        result = parse_page(body, page, size)
        for row in result["records"]:
            if "name" in row and path != "/joblog/pageList":
                row.setdefault(
                    "jobDesc" if path == "/jobinfo/pageList" else "title", row["name"]
                )
        return result

    def rows(self, path, **filters):
        for p in range(1, 101):
            result = self.page(path, p, 100, **filters)
            yield from result["records"]
            if p * 100 >= result["total"] or not result["records"]:
                return
        raise XxlJobError("超过分页查询上限，请缩小查询范围")
