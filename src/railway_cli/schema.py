from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Mapping

import jsonschema


@dataclass(frozen=True)
class ValidationIssue:
    path: tuple[str | int, ...]
    message: str

    @property
    def location(self) -> str:
        if not self.path:
            return "$"
        return "$" + "".join(
            f"[{part}]" if isinstance(part, int) else f".{part}" for part in self.path
        )

    def __str__(self) -> str:
        return f"{self.location}: {self.message}"


class CatalogueSchema:
    def __init__(self, schema: Mapping[str, Any]) -> None:
        try:
            jsonschema.Draft202012Validator.check_schema(schema)
        except jsonschema.SchemaError as exc:
            raise ValueError(f"invalid JSON Schema: {exc.message}") from exc
        self._schema = schema
        self._validator = jsonschema.Draft202012Validator(
            schema,
            format_checker=jsonschema.FormatChecker(),
        )

    @classmethod
    def load(cls, path: Path) -> CatalogueSchema:
        try:
            with path.open("r", encoding="utf-8") as handle:
                schema = json.load(handle)
        except FileNotFoundError as exc:
            raise ValueError(f"schema not found: {path}") from exc
        except json.JSONDecodeError as exc:
            raise ValueError(
                f"schema is not valid JSON at line {exc.lineno}, "
                f"column {exc.colno}: {exc.msg}"
            ) from exc
        if not isinstance(schema, dict):
            raise ValueError("schema root must be an object")
        return cls(schema)

    def resolve(self, definition: Mapping[str, Any]) -> Mapping[str, Any]:
        reference = definition.get("$ref")
        if not isinstance(reference, str):
            return definition
        if not reference.startswith("#/"):
            raise ValueError(f"unsupported non-local schema reference {reference!r}")

        current: Any = self._schema
        for encoded_part in reference[2:].split("/"):
            part = encoded_part.replace("~1", "/").replace("~0", "~")
            if not isinstance(current, Mapping) or part not in current:
                raise ValueError(f"schema reference does not exist: {reference}")
            current = current[part]
        if not isinstance(current, Mapping):
            raise ValueError(f"schema reference does not point to an object: {reference}")
        return self.resolve(current)

    def definition(self, *path: str) -> Mapping[str, Any]:
        current: Mapping[str, Any] = self._schema
        for part in path:
            current = self.resolve(current)
            if part == "items":
                items = current.get("items")
                if not isinstance(items, Mapping):
                    raise ValueError(
                        f"schema array items do not exist: {'.'.join(path)}"
                    )
                current = items
                continue
            properties = current.get("properties")
            if not isinstance(properties, Mapping) or part not in properties:
                raise ValueError(f"schema property does not exist: {'.'.join(path)}")
            candidate = properties[part]
            if not isinstance(candidate, Mapping):
                raise ValueError(f"schema property is not an object: {'.'.join(path)}")
            current = candidate
        return self.resolve(current)

    def enum(self, *path: str) -> list[Any]:
        values = self.definition(*path).get("enum")
        if not isinstance(values, list):
            raise ValueError(f"schema property has no enum: {'.'.join(path)}")
        return list(values)

    def required(self, *path: str) -> tuple[str, ...]:
        values = self.definition(*path).get("required", ())
        if not isinstance(values, list) or not all(
            isinstance(value, str) for value in values
        ):
            return ()
        return tuple(values)

    def validate_document(self, document: Any) -> list[ValidationIssue]:
        errors = sorted(
            self._validator.iter_errors(document),
            key=lambda error: tuple(str(part) for part in error.absolute_path),
        )
        return [
            ValidationIssue(tuple(error.absolute_path), error.message)
            for error in errors
        ]

    def validate_value(self, value: Any, *path: str) -> list[ValidationIssue]:
        definition = self.definition(*path)
        validator = jsonschema.Draft202012Validator(
            definition,
            format_checker=jsonschema.FormatChecker(),
        )
        return [
            ValidationIssue(tuple(error.absolute_path), error.message)
            for error in sorted(
                validator.iter_errors(value),
                key=lambda error: tuple(str(part) for part in error.absolute_path),
            )
        ]

    def property_paths(self, *path: str) -> tuple[str, ...]:
        definition = self.definition(*path)
        properties = definition.get("properties", {})
        if not isinstance(properties, Mapping):
            return ()
        return tuple(str(name) for name in properties)


