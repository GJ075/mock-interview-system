"""API 路由静态检查（P0-8）。

两层：
1. AST 静态解析 backend/app/api/*.py 的 APIRouter 前缀与路由装饰器，
   无任何第三方依赖即可跑，断言关键路由存在；
2. 导入真实 app 路由表复核，缺后端依赖（fastapi 等）时如实 skip。
"""

from __future__ import annotations

import ast
import unittest

from tests._helpers import BACKEND_DIR, ensure_backend_on_path

ensure_backend_on_path()

API_PREFIX = "/api/v1"
HTTP_METHODS = {"get", "post", "put", "patch", "delete"}

REQUIRED_ROUTES = {
    # 面试会话与回放
    ("POST", "/api/v1/sessions"),
    ("GET", "/api/v1/sessions/{session_id}"),
    ("GET", "/api/v1/sessions/{session_id}/replay"),
    ("POST", "/api/v1/sessions/{session_id}/answer"),
    ("POST", "/api/v1/sessions/{session_id}/next"),
    ("POST", "/api/v1/sessions/{session_id}/finish"),
    # 评估报告
    ("POST", "/api/v1/sessions/{session_id}/evaluate"),
    ("GET", "/api/v1/sessions/{session_id}/report"),
    ("GET", "/api/v1/sessions/{session_id}/report/export"),
    # 闭环反馈
    ("GET", "/api/v1/feedback/diagnosis"),
    ("GET", "/api/v1/feedback/recommendations"),
    ("GET", "/api/v1/feedback/plan"),
    ("POST", "/api/v1/feedback/plan"),
    ("GET", "/api/v1/feedback/growth"),
    ("POST", "/api/v1/feedback/retest"),
    # 教师端
    ("GET", "/api/v1/teacher/class-summary"),
    # 管理后台 CRUD
    ("POST", "/api/v1/admin/positions"),
    ("PUT", "/api/v1/admin/positions/{position_id}"),
    ("DELETE", "/api/v1/admin/positions/{position_id}"),
    ("POST", "/api/v1/admin/positions/{position_id}/skill-nodes"),
    ("PUT", "/api/v1/admin/skill-nodes/{node_id}"),
    ("DELETE", "/api/v1/admin/skill-nodes/{node_id}"),
    ("POST", "/api/v1/admin/positions/{position_id}/competency"),
    ("PUT", "/api/v1/admin/competency/{competency_id}"),
    ("DELETE", "/api/v1/admin/competency/{competency_id}"),
    ("GET", "/api/v1/admin/questions"),
    ("POST", "/api/v1/admin/questions"),
    ("POST", "/api/v1/admin/questions/import"),
    ("PUT", "/api/v1/admin/questions/{question_id}"),
    ("DELETE", "/api/v1/admin/questions/{question_id}"),
    ("GET", "/api/v1/admin/knowledge"),
    ("POST", "/api/v1/admin/knowledge/import"),
    ("DELETE", "/api/v1/admin/knowledge/{doc_id}"),
    ("GET", "/api/v1/admin/resources"),
    ("POST", "/api/v1/admin/resources"),
    ("PUT", "/api/v1/admin/resources/{resource_id}"),
    ("DELETE", "/api/v1/admin/resources/{resource_id}"),
    ("GET", "/api/v1/admin/stats"),
}


def collect_routes_from_source() -> set[tuple[str, str]]:
    routes: set[tuple[str, str]] = set()
    api_dir = BACKEND_DIR / "app" / "api"
    for path in sorted(api_dir.glob("*.py")):
        tree = ast.parse(path.read_text(encoding="utf-8"))
        prefix = ""
        for node in ast.walk(tree):
            # router = APIRouter(prefix="/sessions", ...)
            if isinstance(node, ast.Call) and getattr(node.func, "id", "") == "APIRouter":
                for keyword in node.keywords:
                    if keyword.arg == "prefix" and isinstance(keyword.value, ast.Constant):
                        prefix = keyword.value.value
        for node in ast.walk(tree):
            if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                continue
            for decorator in node.decorator_list:
                if not isinstance(decorator, ast.Call):
                    continue
                func = decorator.func
                if not isinstance(func, ast.Attribute) or func.attr not in HTTP_METHODS:
                    continue
                if not decorator.args or not isinstance(decorator.args[0], ast.Constant):
                    continue
                route_path = decorator.args[0].value
                if not isinstance(route_path, str):
                    continue
                routes.add((func.attr.upper(), f"{API_PREFIX}{prefix}{route_path}"))
    return routes


class TestApiRoutesStatic(unittest.TestCase):
    def test_required_routes_exist_in_source(self):
        routes = collect_routes_from_source()
        missing = REQUIRED_ROUTES - routes
        self.assertEqual(
            missing, set(),
            f"关键路由缺失：{sorted(missing)}（源码共解析到 {len(routes)} 条路由）",
        )


def collect_routes_from_app(app) -> set[tuple[str, str]]:
    """兼容新旧 FastAPI 收集 (method, path)。

    旧版：app.routes 直接是带 path/methods 的 Route。
    新版（0.168+）：include_router 的路由被包装成 _IncludedRouter，
    没有 path/methods，需展开：
    1. 优先 effective_route_contexts()，其 path 已含全部前缀；
    2. 否则递归 original_router.routes 并拼 include_context.prefix；
    3. 普通 Route 直接取 path/methods。
    """
    routes: set[tuple[str, str]] = set()

    def add(methods, path):
        if not path:
            return
        for method in methods or set():
            routes.add((method, path))

    def walk(route_list, prefix=""):
        for route in route_list or []:
            contexts = getattr(route, "effective_route_contexts", None)
            if callable(contexts):
                try:
                    for ctx in contexts():
                        add(getattr(ctx, "methods", None),
                            f"{prefix}{getattr(ctx, 'path', '')}")
                    continue
                except Exception:
                    pass  # 落到 original_router 递归
            original = getattr(route, "original_router", None)
            if original is not None:
                ctx = getattr(route, "include_context", None)
                sub_prefix = getattr(ctx, "prefix", "") or ""
                walk(getattr(original, "routes", []), f"{prefix}{sub_prefix}")
                continue
            sub_routes = getattr(route, "routes", None)
            path = getattr(route, "path", None)
            if sub_routes and not getattr(route, "methods", None):
                walk(sub_routes, prefix)
                continue
            add(getattr(route, "methods", None),
                f"{prefix}{path}" if path else None)

    walk(getattr(app, "routes", []))
    return routes


class TestApiRoutesImported(unittest.TestCase):
    def test_required_routes_exist_in_app(self):
        try:
            from app.main import create_app
        except ImportError as exc:
            self.skipTest(
                f"缺后端依赖，无法导入 app 路由表（{type(exc).__name__}: {exc}）；"
                "装好 backend/requirements.txt 后本测试自动转为真实断言，"
                "静态 AST 检查已在上一测试覆盖"
            )
        app = create_app()
        routes = collect_routes_from_app(app)
        missing = REQUIRED_ROUTES - routes
        self.assertEqual(missing, set(), f"app 路由表缺失关键路由：{sorted(missing)}")


if __name__ == "__main__":
    unittest.main()
