"""JSON validity and schema adherence."""

from __future__ import annotations

from typing import Any

from ..schemas import TestCase
from ..textutils import extract_json
from .base import EvalContext, EvalResult, Evaluator

_TYPES = {
    "string": str,
    "number": (int, float),
    "integer": int,
    "boolean": bool,
    "array": list,
    "object": dict,
    "null": type(None),
}


def validate_schema(obj: Any, schema: dict[str, Any], path: str = "$") -> list[str]:
    """Validate against a practical subset of JSON Schema.

    Supports: type, enum, required, properties, items, minimum, maximum,
    minItems, maxItems, minLength, maxLength. Returns a list of violations.
    """
    errors: list[str] = []
    expected_type = schema.get("type")
    if expected_type:
        py_type = _TYPES.get(expected_type)
        ok = isinstance(obj, py_type) if py_type else True
        if expected_type in ("number", "integer") and isinstance(obj, bool):
            ok = False
        if not ok:
            return [f"{path}: expected {expected_type}, got {type(obj).__name__}"]

    if "enum" in schema and obj not in schema["enum"]:
        errors.append(f"{path}: {obj!r} not in {schema['enum']}")
    if isinstance(obj, (int, float)) and not isinstance(obj, bool):
        if "minimum" in schema and obj < schema["minimum"]:
            errors.append(f"{path}: {obj} < minimum {schema['minimum']}")
        if "maximum" in schema and obj > schema["maximum"]:
            errors.append(f"{path}: {obj} > maximum {schema['maximum']}")
    if isinstance(obj, str):
        if "minLength" in schema and len(obj) < schema["minLength"]:
            errors.append(f"{path}: shorter than {schema['minLength']}")
        if "maxLength" in schema and len(obj) > schema["maxLength"]:
            errors.append(f"{path}: longer than {schema['maxLength']}")
    if isinstance(obj, list):
        if "minItems" in schema and len(obj) < schema["minItems"]:
            errors.append(f"{path}: fewer than {schema['minItems']} items")
        if "maxItems" in schema and len(obj) > schema["maxItems"]:
            errors.append(f"{path}: more than {schema['maxItems']} items")
        if "items" in schema:
            for i, item in enumerate(obj):
                errors.extend(validate_schema(item, schema["items"], f"{path}[{i}]"))
    if isinstance(obj, dict):
        for key in schema.get("required", []):
            if key not in obj:
                errors.append(f"{path}: missing required field '{key}'")
        for key, sub in schema.get("properties", {}).items():
            if key in obj:
                errors.extend(validate_schema(obj[key], sub, f"{path}.{key}"))
    return errors


class JsonValidity(Evaluator):
    """1.0 if the response parses as JSON.

    params:
      strict (bool, default False): require the *entire* response to be JSON.
        When False, JSON wrapped in markdown fences or prose is accepted.
    """

    name = "json_validity"

    def evaluate(self, output: str, case: TestCase, ctx: EvalContext, **params) -> EvalResult:
        obj, err = extract_json(output, strict=params.get("strict", False))
        if obj is None:
            return EvalResult(0.0, err or "not JSON")
        return EvalResult(1.0, "valid JSON")


class SchemaAdherence(Evaluator):
    """Fraction of schema checks passed (requires `response_schema` in the config).

    Score = 1 - violations / checks, where checks counts required fields and
    typed properties. Unparseable output scores 0.
    """

    name = "schema_adherence"

    def evaluate(self, output: str, case: TestCase, ctx: EvalContext, **params) -> EvalResult:
        schema = params.get("schema") or ctx.response_schema
        if not schema:
            return EvalResult(None, "no response_schema configured")
        obj, err = extract_json(output, strict=params.get("strict", False))
        if obj is None:
            return EvalResult(0.0, err or "not JSON")
        errors = validate_schema(obj, schema)
        checks = max(1, len(schema.get("required", [])) + len(schema.get("properties", {})))
        score = max(0.0, 1.0 - len(errors) / checks)
        return EvalResult(round(score, 4), "; ".join(errors) or "schema OK")
