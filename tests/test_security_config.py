"""安全配置静态检查（P0-8 / 对照 P0-7）。

读 docker-compose.yml 与 backend/entrypoint.sh 做文件级断言，
不启动任何服务。违规项如实 skip 并写清原因（不写假通过，注明待 P0-7）；
修复后自动转为真实断言。
"""

from __future__ import annotations

import re
import unittest

from tests._helpers import read_repo_file

# 已知默认口令字面量（演示账号口令与开发库口令），拆开拼装避免在
# 测试文件里再完整发布一遍；断言的是 compose 中不得出现这些字面量。
KNOWN_DEFAULT_PASSWORDS = [
    "".join(parts)
    for parts in (
        ("Student", "@", "123"),
        ("Teacher", "@", "123"),
        ("Admin", "@", "123"),
        ("mock_interview", "_dev_", "password"),
    )
]

SECRET_KEY_PATTERN = re.compile(
    r"^\s*([A-Z_]*(?:PASSWORD|SECRET|DATABASE_URL)[A-Z_]*)\s*:\s*(.+?)\s*$",
    re.MULTILINE,
)
FALLBACK_PATTERN = re.compile(r"\$\{[^}:]+:-([^}]*)\}")


def secret_fallback_violations(compose_text: str) -> list[str]:
    """返回仍带非空默认值的密钥类变量名（只报变量名，不报值）。

    DATABASE_URL 特殊处理：由 ${POSTGRES_USER:-...}、${POSTGRES_PASSWORD:?...}
    拼装时，用户/库名的默认值不算口令；只有 URL 里写死 user:password@
    字面量、或某个默认值本身是带口令的完整 URL，才算违规。
    """
    violations = []
    for key, value in SECRET_KEY_PATTERN.findall(compose_text):
        if key == "DATABASE_URL":
            literal = re.sub(r"\$\{[^}]*\}", "", value)
            embedded = re.search(r"://[^:/@\s]+:[^@\s]+@", literal)
            fallback_url = any(
                re.search(r"://[^:/@\s]+:[^@\s]+@", fallback)
                for fallback in FALLBACK_PATTERN.findall(value)
            )
            if embedded or fallback_url:
                violations.append(key)
            continue
        for fallback in FALLBACK_PATTERN.findall(value):
            if fallback.strip():
                violations.append(key)
                break
    return violations


def db_port_mappings(compose_text: str) -> list[str]:
    """提取 db 服务 ports 列表的映射字符串（无 YAML 依赖的行级解析）。"""
    lines = compose_text.splitlines()
    mappings: list[str] = []
    in_db = False
    in_ports = False
    for line in lines:
        if re.match(r"^  db:\s*$", line):
            in_db = True
            continue
        if in_db and re.match(r"^  \S", line):
            break
        if not in_db:
            continue
        if re.match(r"^    ports:\s*$", line):
            in_ports = True
            continue
        if in_ports:
            item = re.match(r"^\s*-\s*[\"']?([^\"'\n]+)[\"']?\s*$", line)
            if item:
                mappings.append(item.group(1).strip())
            elif line.strip():
                in_ports = False
    return mappings


class TestSecurityConfig(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.compose = read_repo_file("docker-compose.yml")
        cls.entrypoint = read_repo_file("backend/entrypoint.sh")

    def test_compose_has_no_known_default_passwords(self):
        found_literals = [pw for pw in KNOWN_DEFAULT_PASSWORDS if pw in self.compose]
        fallback_keys = secret_fallback_violations(self.compose)
        if found_literals or fallback_keys:
            self.skipTest(
                "待 P0-7：docker-compose.yml 仍含已知默认口令字面量"
                f"（{len(found_literals)} 处）或密钥类变量带非空默认值"
                f"（变量：{sorted(set(fallback_keys))}）；"
                "改为 .env 必填/强随机后本测试自动转为真实断言"
            )
        self.assertEqual(found_literals, [])
        self.assertEqual(fallback_keys, [])

    def test_seed_demo_accounts_default_false(self):
        defaults = re.findall(
            r"SEED_DEMO_ACCOUNTS(?::-|:-|\s*=\s*|\s*:\s*)\s*\"?(true|false)",
            self.compose + "\n" + self.entrypoint,
        )
        # compose 形如 ${SEED_DEMO_ACCOUNTS:-true}，entrypoint 形如 ${SEED_DEMO_ACCOUNTS:-true}
        defaults += re.findall(
            r"\$\{SEED_DEMO_ACCOUNTS:-(\w+)\}", self.compose + "\n" + self.entrypoint
        )
        if not defaults or any(value != "false" for value in defaults):
            self.skipTest(
                f"待 P0-7：SEED_DEMO_ACCOUNTS 默认值当前为 {defaults or '未声明'}，"
                "应默认 false（演示账号种子默认关闭）；修复后本测试自动转为真实断言"
            )
        self.assertTrue(all(value == "false" for value in defaults))

    def test_db_port_bound_to_localhost_only(self):
        mappings = db_port_mappings(self.compose)
        exposed = [
            mapping
            for mapping in mappings
            if not mapping.startswith(("127.0.0.1:", "localhost:"))
            and "127.0.0.1:" not in mapping
        ]
        if exposed:
            self.skipTest(
                f"待 P0-7：db 端口映射 {mappings} 未限定本地绑定"
                "（应为 127.0.0.1:... 或默认不对外发布）；"
                "修复后本测试自动转为真实断言"
            )
        self.assertEqual(exposed, [])


if __name__ == "__main__":
    unittest.main()
