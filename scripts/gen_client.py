from __future__ import annotations

import keyword
import re
import typing
from pathlib import Path

import orjson as json

from tochka_client import models

ROOT = Path(__file__).resolve().parent.parent
SWAGGER = ROOT / "swagger.json"
OUT_DIR = ROOT / "src" / "tochka_client" / "mixins"

HTTP_METHODS = ("get", "post", "put", "delete", "patch")
TYPE_MAP = {"integer": "int", "number": "float", "boolean": "bool", "string": "str"}

SERVICE_CLASS = {
    "acquiring": "AcquiringMixin",
    "consent": "ConsentMixin",
    "invoice": "InvoiceMixin",
    "open_banking": "OpenBankingMixin",
    "payment": "PaymentMixin",
    "sbp": "SBPMixin",
    "webhook": "WebhookMixin",
}


def snake(name: str) -> str:
    name = re.sub(r"[^0-9a-zA-Z]+", "_", name)
    name = re.sub(r"(?<=[a-z0-9])(?=[A-Z])", "_", name)
    name = re.sub(r"_+", "_", name).strip("_").lower()
    if keyword.iskeyword(name):
        name += "_"
    return name


def ref_name(schema: dict[str, typing.Any] | None) -> str | None:
    if not isinstance(schema, dict):
        return None
    if "$ref" in schema:
        return typing.cast("str", schema["$ref"].split("/")[-1])
    if schema.get("type") == "array":
        return ref_name(schema.get("items"))
    return schema.get("type")


def model_class(name: str | None) -> str | None:
    """Resolve a swagger component name to its generated class, or None for raw bodies."""
    if not name or name == "string":
        return None
    if hasattr(models, name):
        return name
    pascal = "".join(part.title() if "_" in part or part.islower() else part for part in name.split("__"))
    pascal = "".join(seg[:1].upper() + seg[1:] for seg in pascal.split("_"))
    if hasattr(models, pascal):
        return pascal
    raise SystemExit(f"cannot resolve response model for schema {name!r}")


def body_schema(op: dict[str, typing.Any]) -> str | None:
    content = (op.get("requestBody") or {}).get("content", {})
    for value in content.values():
        return ref_name(value.get("schema"))
    return None


def response_schema(op: dict[str, typing.Any]) -> str | None:
    responses = op.get("responses", {})
    for code in ("200", "201", "202"):
        if code in responses:
            for value in responses[code].get("content", {}).values():
                return ref_name(value.get("schema"))
    return None


def py_path(path: str) -> str:
    return re.sub(r"\{(\w+)\}", lambda m: "{" + snake(m.group(1)) + "}", path)


def camel(name: str) -> str:
    return "".join(part[:1].upper() + part[1:] for part in name.split("_"))


def build_method(path: str, method: str, op: dict[str, typing.Any], service: str) -> tuple[str, str | None]:
    """Return (method source, query TypedDict source or None)."""
    clean = op["operationId"].split(f"_{service}_v1_0_")[0]

    path_params: list[tuple[str, str]] = []  # (py_name, hint)
    query_params: list[tuple[str, str, str, bool]] = []  # (py_name, wire, hint, required)
    headers: list[tuple[str, str]] = []  # (py_name, wire)

    for p in op.get("parameters", []):
        wire = p["name"]
        py = snake(wire)
        hint = TYPE_MAP.get((p.get("schema") or {}).get("type", "string"), "str")
        loc = p["in"]
        if loc == "path":
            path_params.append((py, hint))
        elif loc == "query":
            query_params.append((py, wire, hint, bool(p.get("required"))))
        elif loc == "header":
            headers.append((py, wire))

    body_class = model_class(body_schema(op))
    resp_class = model_class(response_schema(op))

    typed_dict: str | None = None
    query_arg: str | None = None
    query_call: str | None = None
    if query_params:
        td_name = f"{camel(clean)}Query"
        typed_dict = build_query_typed_dict(td_name, query_params)
        query_arg = f"**query: Unpack[{td_name}]"
        pairs = ", ".join(
            f'"{wire}": query["{py}"]' if req else f'"{wire}": query.get("{py}")' for py, wire, _, req in query_params
        )
        query_call = f"            query={{{pairs}}},"

    args = ["self"]
    args += [f"{py}: {hint}" for py, hint in path_params]
    if body_class:
        args.append(f"data: models.{body_class}")
    args += [f"{py}: str | None = None" for py, _ in headers]
    if query_arg:
        args.append(query_arg)  # **kwargs must stay last

    ret = f"models.{resp_class}" if resp_class else "bytes | None"
    sig = format_signature(clean, args, ret)

    path_repr = py_path(path)
    prefix = "f" if "{" in path_repr else ""
    call = [f'            "{method.upper()}",', f"            {prefix}{path_repr!r},"]
    if query_call:
        call.append(query_call)
    if headers:
        pairs = ", ".join(f'"{wire}": {py}' for py, wire in headers)
        call.append(f"            headers={{{pairs}}},")
    if body_class:
        call.append("            body=data,")
    if resp_class:
        call.append(f"            response_model=models.{resp_class},")
    body_lines = "\n".join(call)

    return f"{sig}\n        return await self._request(\n{body_lines}\n        )\n", typed_dict


def build_query_typed_dict(name: str, params: list[tuple[str, str, str, bool]]) -> str:
    lines = [f"class {name}(TypedDict):"]
    for py, _, hint, required in params:
        lines.append(f"    {py}: {hint}" if required else f"    {py}: NotRequired[{hint}]")
    return "\n".join(lines) + "\n"


def format_signature(name: str, args: list[str], ret: str) -> str:
    one_line = f"    async def {name}({', '.join(args)}) -> {ret}:"
    if len(one_line) <= 120:
        return one_line
    inner = ",\n".join("        " + a for a in args)
    return f"    async def {name}(\n{inner},\n    ) -> {ret}:"


def main() -> None:
    spec = json.loads(SWAGGER.read_text())
    methods_by_service: dict[str, list[str]] = {svc: [] for svc in SERVICE_CLASS}
    dicts_by_service: dict[str, list[str]] = {svc: [] for svc in SERVICE_CLASS}

    for path, item in spec["paths"].items():
        service = path.split("/")[1].replace("-", "_")
        for method, op in item.items():
            if method not in HTTP_METHODS:
                continue
            method_src, typed_dict = build_method(path, method, op, service)
            methods_by_service[service].append(method_src)
            if typed_dict:
                dicts_by_service[service].append(typed_dict)

    OUT_DIR.mkdir(exist_ok=True)
    for service, methods in methods_by_service.items():
        cls = SERVICE_CLASS[service]
        dicts = dicts_by_service[service]
        lines = [
            "# Generated by scripts/gen_client.py from swagger.json. Do not edit by hand.",
            "from __future__ import annotations",
            "",
        ]
        if dicts:
            names = ["TypedDict", "Unpack"]
            if any("NotRequired[" in d for d in dicts):
                names.insert(0, "NotRequired")
            lines.append(f"from typing import {', '.join(names)}")
            lines.append("")
        lines += ["from .. import models", "from .._base import ServiceBase", "", ""]
        text = "\n".join(lines)
        if dicts:
            text += "\n\n".join(dicts) + "\n\n"
        text += f"class {cls}(ServiceBase):\n\n" + "\n".join(methods)
        (OUT_DIR / f"{service}.py").write_text(text)

    init_lines = ["# Generated by scripts/gen_client.py. Do not edit by hand."]
    for service, cls in SERVICE_CLASS.items():
        init_lines.append(f"from .{service} import {cls}")
    init_lines.append("")
    init_lines.append("__all__ = [")
    for cls in SERVICE_CLASS.values():
        init_lines.append(f'    "{cls}",')
    init_lines.append("]")
    (OUT_DIR / "__init__.py").write_text("\n".join(init_lines) + "\n")

    total = sum(len(m) for m in methods_by_service.values())
    print(f"generated {len(SERVICE_CLASS)} mixins, {total} methods")


if __name__ == "__main__":
    main()
