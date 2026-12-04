import json
from pathlib import Path
from typing import Any

from fastapi.routing import iter_route_contexts

from app.main import app

DOCS_OPENAPI_PATH = Path(__file__).resolve().parents[2] / "docs" / "openapi.json"
HTTP_METHODS = {"get", "put", "post", "delete", "options", "head", "patch", "trace"}
REQUIRED_PATHS = {
    "/api/v1/events/ble",
    "/api/v1/events/camera",
    "/api/v1/assets/{asset_id}/operational-status",
    "/api/v1/assets",
    "/api/v1/assets/{asset_id}",
    "/api/v1/assets/{asset_id}/history",
    "/api/v1/inventory",
    "/api/v1/alerts",
    "/api/v1/alerts/{alert_id}/confirm",
    "/api/v1/forecast",
    "/api/v1/cmms/work-orders",
    "/api/v1/webhooks/{channel}",
}


def _saved_document() -> dict[str, Any]:
    return json.loads(DOCS_OPENAPI_PATH.read_text(encoding="utf-8"))


def _operations(document: dict[str, Any]) -> dict[tuple[str, str], dict[str, Any]]:
    return {
        (method.upper(), path): operation
        for path, item in document["paths"].items()
        for method, operation in item.items()
        if method in HTTP_METHODS
    }


def _live_operations() -> set[tuple[str, str]]:
    """Every route the running app serves, other than FastAPI's own doc pages.

    Included routers are not listed directly in app.routes, so they are walked
    with FastAPI's own iterator. Hidden and non-HTTP routes are counted too.
    """
    doc_pages = {
        app.openapi_url,
        app.docs_url,
        app.swagger_ui_oauth2_redirect_url,
        app.redoc_url,
    }
    return {
        (method, context.path)
        for context in iter_route_contexts(app.routes)
        if context.path not in doc_pages
        for method in context.methods or {"NOT HTTP"}
    }


def test_openapi_spec_version_is_3_1() -> None:
    assert app.openapi()["openapi"].startswith("3.1")


def test_title_and_version() -> None:
    info = _saved_document()["info"]

    assert (info["title"], info["version"]) == ("FloorTrack AI", "1.0.0")


def test_live_routes_equal_the_saved_document() -> None:
    live = _live_operations()
    saved = set(_operations(_saved_document()))

    assert REQUIRED_PATHS <= {path for _, path in live}
    assert sorted(live - saved) == [], "served but not in docs/openapi.json"
    assert sorted(saved - live) == [], "in docs/openapi.json but not served"


def test_saved_document_is_the_one_the_app_generates() -> None:
    generated = json.loads(json.dumps(app.openapi()))

    assert _saved_document() == generated, (
        "docs/openapi.json is out of date; regenerate it from app.openapi()"
    )


def _untyped_parts(
    schema: dict[str, Any], components: dict[str, Any], seen: set[str]
) -> list[str]:
    """Why a response schema does not say what the response contains."""
    if "$ref" in schema:
        name = schema["$ref"].rsplit("/", 1)[-1]
        if name in seen:
            return []
        seen.add(name)
        model = components[name]
        if not model.get("properties"):
            return [f"{name} declares no fields"]
        problems = []
        if model.get("additionalProperties") is not False:
            problems.append(f"{name} allows undeclared fields")
        for child in model["properties"].values():
            if "$ref" in child or "anyOf" in child or "oneOf" in child:
                problems += _nested_models(child, components, seen)
            elif child.get("type") == "array":
                problems += _nested_models(child.get("items", {}), components, seen)
        return problems
    if schema.get("type") == "array":
        return _untyped_parts(schema.get("items", {}), components, seen)
    choices = schema.get("anyOf") or schema.get("oneOf")
    if choices:
        return [
            problem
            for choice in choices
            for problem in _untyped_parts(choice, components, seen)
        ]
    return [f"free-form schema {schema}"]


def _nested_models(
    schema: dict[str, Any], components: dict[str, Any], seen: set[str]
) -> list[str]:
    """Check models used inside a field; plain values and stored JSON may follow."""
    if "$ref" in schema:
        return _untyped_parts(schema, components, seen)
    children = schema.get("anyOf", []) + schema.get("oneOf", [])
    if "items" in schema:
        children.append(schema["items"])
    return [
        problem
        for child in children
        for problem in _nested_models(child, components, seen)
    ]


def test_every_success_response_is_typed() -> None:
    document = _saved_document()
    components = document["components"]["schemas"]
    problems = []

    for operation_id, operation in _operations(document).items():
        successes = {
            status: response
            for status, response in operation["responses"].items()
            if status.startswith("2")
        }
        assert successes, operation_id
        for status, response in successes.items():
            schema = response.get("content", {}).get("application/json", {})
            problems += [
                (*operation_id, status, problem)
                for problem in _untyped_parts(
                    schema.get("schema", {}), components, set()
                )
            ]

    assert problems == []


def test_repeated_events_are_documented() -> None:
    operations = _operations(_saved_document())

    for path in ("/api/v1/events/ble", "/api/v1/events/camera"):
        assert {"200", "201"} <= set(operations[("POST", path)]["responses"]), path


def test_required_endpoints_are_documented() -> None:
    assert REQUIRED_PATHS <= set(_saved_document()["paths"])
