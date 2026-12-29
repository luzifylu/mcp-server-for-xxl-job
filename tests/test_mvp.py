import base64
import unittest
from types import SimpleNamespace
from unittest.mock import patch

import httpx

from app import client, main


def context(**headers):
    request = SimpleNamespace(headers=headers)
    return SimpleNamespace(request_context=SimpleNamespace(request=request))


class Fixture(unittest.TestCase):
    def setUp(self):
        client._cache.clear()
        self.modern = False
        self.admin = True
        self.logins = []
        self.changes = []
        self.redirect = None
        self.ctx = context(
            **{
                "x-xxl-user": "alice",
                "x-xxl-password": "test:password",
                "x-xxl-alarm-email": "team@example.invalid",
            }
        )
        self.patch = patch.object(client.httpx, "post", side_effect=self.post)
        self.patch.start()
        self.addCleanup(self.patch.stop)

    def post(self, url, data, cookies, **kwargs):
        path = url[len(main.ADMIN_URL) :]
        if path == "/auth/doLogin" and not self.modern:
            return httpx.Response(302, headers={"location": "/toLogin"})
        if path == ("/auth/doLogin" if self.modern else "/login"):
            self.logins.append(data["userName"])
            if data["password"] != "test:password":
                return httpx.Response(200, json={"code": 500})
            return httpx.Response(
                200,
                json={"code": 200},
                headers={"set-cookie": "session=" + data["userName"] + "; Path=/"},
                request=httpx.Request("POST", url),
            )
        if self.redirect == path:
            self.redirect = None
            return httpx.Response(302, headers={"location": "/toLogin"})
        if path == "/jobinfo":
            return httpx.Response(
                200,
                text='<select id="jobGroup"><option value="1">Demo</option></select>',
            )
        if path.endswith("/pageList"):
            self.assertIn("offset" if self.modern else "start", data)
            if path == "/jobgroup/pageList":
                if not self.admin:
                    return httpx.Response(403)
                rows = [
                    {"id": 1, "appname": "app1", "addressType": 0, "title": "group"}
                ]
            elif path == "/jobinfo/pageList":
                self.assertIn("name" if self.modern else "jobDesc", data)
                if not self.admin:
                    self.assertEqual(data["jobGroup"], 1)
                rows = [
                    {
                        "id": 42,
                        "jobGroup": 1,
                        ("name" if self.modern else "jobDesc"): "task",
                        "author": cookies["session"],
                        "executorHandler": "handler",
                        "glueType": "BEAN",
                        "executorParam": "keep",
                        "scheduleType": "NONE",
                    }
                ]
            else:
                rows = []
            body = (
                {"code": 200, "data": {"data": rows, "total": len(rows)}}
                if self.modern
                else {"recordsTotal": len(rows), "data": rows}
            )
            return httpx.Response(200, json=body)
        self.changes.append((path, data))
        return httpx.Response(200, json={"code": 200, "data": "42", "content": "42"})

    def test_headers_basic_and_isolation(self):
        with self.assertRaises(client.XxlJobError):
            main.list_jobs(ctx=context())
        for user in ("alice", "bob", "alice"):
            token = base64.b64encode(f"{user}:test:password".encode()).decode()
            result = main.get_job(42, ctx=context(authorization="Basic " + token))
            self.assertEqual(result["author"], user)
        self.assertEqual(self.logins, ["alice", "bob"])
        with self.assertRaises(client.XxlJobError):
            main.get_job(
                42, ctx=context(**{"x-xxl-user": "alice", "x-xxl-password": "wrong"})
            )

    def test_regular_user_scope(self):
        self.admin = False
        self.assertEqual(main.list_jobs(ctx=self.ctx)["total"], 1)
        self.assertEqual(main.list_job_groups(ctx=self.ctx)["records"][0]["id"], 1)
        with self.assertRaises(client.XxlJobError):
            main.list_jobs(jobGroup=2, ctx=self.ctx)
        with self.assertRaises(client.XxlJobError):
            main.start_job(42, ctx=self.ctx)
        with self.assertRaises(client.XxlJobError):
            main.get_job_log_content(9, ctx=self.ctx)
        self.assertFalse(self.changes)

    def test_update_preserves_handler_and_zero(self):
        main.update_job(
            42, author="new", executorParam="", executorTimeout=0, ctx=self.ctx
        )
        path, form = self.changes[0]
        self.assertEqual(path, "/jobinfo/update")
        self.assertEqual(form["executorHandler"], "handler")
        self.assertEqual(form["executorParam"], "")
        self.assertEqual(form["executorTimeout"], 0)

    def test_alarm_email_precedence(self):
        headers = self.ctx.request_context.request.headers
        for default, override, expected in (
            (None, "", ""),
            ("", "", ""),
            ("team@example.invalid", "", "team@example.invalid"),
            ("team@example.invalid", "job@example.invalid", "job@example.invalid"),
        ):
            with self.subTest(default=default, override=override):
                if default is None:
                    headers.pop("x-xxl-alarm-email", None)
                else:
                    headers["x-xxl-alarm-email"] = default
                main.add_job(
                    1,
                    "demo",
                    "",
                    "owner",
                    scheduleType="NONE",
                    executorHandler="handler",
                    alarmEmail=override,
                    ctx=self.ctx,
                )
                self.assertEqual(self.changes[-1][1]["alarmEmail"], expected)

    def test_routes(self):
        for modern in (False, True):
            client._cache.clear()
            self.modern = modern
            self.changes.clear()
            main.add_job_group("app1", "group", ctx=self.ctx)
            main.add_job(
                1,
                "shell",
                "",
                "owner",
                glueType="GLUE_SHELL",
                glueSource="echo ok",
                scheduleType="NONE",
                ctx=self.ctx,
            )
            main.start_job(42, ctx=self.ctx)
            main.stop_job(42, ctx=self.ctx)
            main.trigger_job(42, ctx=self.ctx)
            main.delete_job(42, ctx=self.ctx)
            main.delete_job_group(1, ctx=self.ctx)
            self.assertEqual(len(self.changes), 7)
            self.assertEqual(
                self.changes[0][0], "/jobgroup/insert" if modern else "/jobgroup/save"
            )
            self.assertEqual(
                self.changes[1][0], "/jobinfo/insert" if modern else "/jobinfo/add"
            )
            self.assertEqual(self.changes[1][1]["alarmEmail"], "team@example.invalid")
            self.assertEqual(self.changes[1][1]["glueSource"], "echo ok")
            self.assertEqual(self.changes[2][1], {"ids[]" if modern else "id": 42})
            self.assertEqual(self.changes[4][1]["id"], 42)
            self.assertEqual(
                self.changes[5][0], "/jobinfo/delete" if modern else "/jobinfo/remove"
            )

    def test_session_expiry(self):
        self.redirect = "/jobinfo/pageList"
        main.list_jobs(ctx=self.ctx)
        self.assertEqual(len(self.logins), 2)
        self.redirect = "/jobinfo/trigger"
        with self.assertRaises(client.XxlJobError):
            main.trigger_job(42, ctx=self.ctx)
        self.assertFalse(self.changes)

    def test_pages_and_preview(self):
        with self.assertRaises(client.XxlJobError):
            client.parse_page({"code": 500}, 1, 10)
        self.assertEqual(client.parse_trigger_time_xml(["a"]), ["a"])
        self.assertEqual(client.parse_trigger_time_xml("<list><s>t</s></list>"), ["t"])


if __name__ == "__main__":
    unittest.main()
