"""Validate public examples without a running Admin or Python dependencies."""

import ast
import json
import re
import tomllib
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class DocumentationTests(unittest.TestCase):
    def test_tool_reference(self):
        module = ast.parse((ROOT / "app/main.py").read_text(encoding="utf-8"))
        tools = {
            node.name: node
            for node in module.body
            if isinstance(node, ast.FunctionDef)
            and any(
                isinstance(d, ast.Name) and d.id == "tool" for d in node.decorator_list
            )
        }
        text = (ROOT / "docs/tools.md").read_text(encoding="utf-8")
        documented = re.findall(r"^\| `([a-z_]+)` \|", text, flags=re.MULTILINE)
        self.assertCountEqual(documented, tools.keys())
        job = json.loads(re.search(r"```json\s+([\s\S]+?)```", text).group(1))
        args = tools["add_job"].args
        names = [arg.arg for arg in args.args]
        self.assertFalse(set(job) - set(names))
        self.assertTrue(set(names[: len(names) - len(args.defaults)]) <= job.keys())

    def test_client_configuration(self):
        for filename in ("README.md", "README.en.md"):
            text = (ROOT / filename).read_text(encoding="utf-8")
            example = re.search(r"```json\s+([\s\S]+?)```", text)
            self.assertIsNotNone(example)
            entry = json.loads(example.group(1))["mcpServers"]["xxl-job"]
            self.assertEqual(entry["url"], "http://127.0.0.1:8765/mcp")
            self.assertEqual(
                set(entry["headers"]),
                {"X-XXL-User", "X-XXL-Password", "X-XXL-Alarm-Email"},
            )

    def test_codex_configuration(self):
        for filename in ("README.md", "README.en.md"):
            with self.subTest(filename=filename):
                text = (ROOT / filename).read_text(encoding="utf-8")
                sample = re.search(r"```toml\s+([\s\S]+?)```", text)
                self.assertIsNotNone(sample)
                entry = tomllib.loads(sample.group(1))["mcp_servers"]["xxl-job"]
                self.assertEqual(entry["url"], "http://127.0.0.1:8765/mcp")
                self.assertEqual(
                    entry["env_http_headers"],
                    {"X-XXL-User": "XXL_USER", "X-XXL-Password": "XXL_PASSWORD"},
                )

    def test_relative_links(self):
        for path in [*ROOT.glob("*.md"), *(ROOT / "docs").glob("*.md")]:
            text = path.read_text(encoding="utf-8")
            for url in re.findall(r"\]\(([^)]+)\)", text):
                if "://" in url:
                    continue
                name, _, fragment = url.partition("#")
                target = path.parent / name if name else path
                self.assertTrue(target.is_file(), f"{path.name}: {url}")
                if fragment:
                    titles = re.findall(
                        r"^#+ (.+)$", target.read_text(encoding="utf-8"), re.MULTILINE
                    )
                    anchors = [
                        re.sub(r"[^\w -]", "", title.lower()).replace(" ", "-")
                        for title in titles
                    ]
                    self.assertIn(fragment, anchors, f"{path.name}: {url}")
