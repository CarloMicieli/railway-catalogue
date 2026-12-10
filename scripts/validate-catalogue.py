#!/usr/bin/env python3

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any, Iterable

try:
    import jsonschema
except ImportError:
    print(
        "Error: missing dependency 'jsonschema'. "
        "Install it with 'python3 -m pip install -r requirements.txt'.",
        file=sys.stderr,
    )
    sys.exit(2)


ROOT = Path(__file__).resolve().parent.parent
MODELS_DIR = ROOT / "models"
SCHEMA_PATH = ROOT / "schemas" / "catalogue-model-v1.schema.json"


def format_path(path: Path) -> str:
    try:
        return str(path.relative_to(ROOT))
    except ValueError:
        return str(path)


def json_pointer(instance_path: Iterable[Any]) -> str:
    parts = list(instance_path)
    if not parts:
        return "$"
    return "$" + "".join(
        f"[{int(part)}]" if isinstance(part, int) else f".{part}"
        for part in parts
    )


def load_json(path: Path) -> Any:
    with path.open("r", encoding="utf-8") as handle:
        return json.load(handle)


def main() -> int:
    errors: list[str] = []

    try:
        schema = load_json(SCHEMA_PATH)
        jsonschema.Draft202012Validator.check_schema(schema)
        validator = jsonschema.Draft202012Validator(
            schema,
            format_checker=jsonschema.FormatChecker(),
        )
    except FileNotFoundError:
        print(f"Error: schema not found: {format_path(SCHEMA_PATH)}", file=sys.stderr)
        return 2
    except json.JSONDecodeError as exc:
        errors.append(
            f"{format_path(SCHEMA_PATH)}: invalid JSON at line {exc.lineno}, "
            f"column {exc.colno}: {exc.msg}"
        )
        validator = None
    except jsonschema.SchemaError as exc:
        print(
            f"Error: invalid JSON Schema {format_path(SCHEMA_PATH)}: {exc.message}",
            file=sys.stderr,
        )
        return 2

    if not MODELS_DIR.is_dir():
        print(f"Error: models directory not found: {format_path(MODELS_DIR)}", file=sys.stderr)
        return 2

    for path in sorted(MODELS_DIR.rglob("*.json")):
        display_path = format_path(path)

        try:
            record = load_json(path)
        except json.JSONDecodeError as exc:
            errors.append(
                f"{display_path}: invalid JSON at line {exc.lineno}, "
                f"column {exc.colno}: {exc.msg}"
            )
            continue
        except UnicodeDecodeError as exc:
            errors.append(f"{display_path}: file is not valid UTF-8: {exc}")
            continue

        if not isinstance(record, dict):
            errors.append(f"{display_path}: $. top-level JSON value must be an object")
            continue

        if validator is not None:
            validation_errors = sorted(
                validator.iter_errors(record),
                key=lambda err: tuple(str(part) for part in err.absolute_path),
            )
            for exc in validation_errors:
                location = json_pointer(exc.absolute_path)
                errors.append(f"{display_path}: {location}: {exc.message}")

        relative = path.relative_to(MODELS_DIR)
        parts = relative.parts
        if len(parts) != 2:
            errors.append(
                f"{display_path}: $. expected path models/{{manufacturer-slug}}/"
                "{product-code}.json"
            )
            continue

        manufacturer_slug = parts[0]
        product_code = path.stem

        manufacturer = record.get("manufacturer")
        railway_model = record.get("railwayModel")
        railway_companies = record.get("railwayCompanies")

        manufacturer_id = (
            manufacturer.get("id") if isinstance(manufacturer, dict) else None
        )
        if isinstance(manufacturer_id, str):
            expected_manufacturer_id = f"trn:manufacturer:{manufacturer_slug}"
            if manufacturer_id != expected_manufacturer_id:
                errors.append(
                    f"{display_path}: $.manufacturer.id: manufacturer ID "
                    f"{manufacturer_id!r} does not match path slug "
                    f"{manufacturer_slug!r}; expected {expected_manufacturer_id!r}"
                )

        if isinstance(railway_model, dict):
            model_product_code = railway_model.get("productCode")
            if model_product_code != product_code:
                errors.append(
                    f"{display_path}: $.railwayModel.productCode: value "
                    f"{model_product_code!r} does not match filename product code "
                    f"{product_code!r}"
                )

            model_manufacturer_id = railway_model.get("manufacturerId")
            if isinstance(manufacturer_id, str) and model_manufacturer_id != manufacturer_id:
                errors.append(
                    f"{display_path}: $.railwayModel.manufacturerId: value "
                    f"{model_manufacturer_id!r} does not match declared manufacturer ID "
                    f"{manufacturer_id!r}"
                )

            model_id = railway_model.get("id")
            if isinstance(model_id, str):
                expected_model_id = (
                    f"trn:railway-model:{manufacturer_slug}:{model_product_code}"
                    if isinstance(model_product_code, str)
                    else None
                )
                if expected_model_id is not None and model_id != expected_model_id:
                    errors.append(
                        f"{display_path}: $.railwayModel.id: value {model_id!r} "
                        f"does not match {expected_model_id!r}"
                    )

            company_ids: set[str] = set()
            if isinstance(railway_companies, list):
                for index, company in enumerate(railway_companies):
                    if isinstance(company, dict) and isinstance(company.get("id"), str):
                        company_ids.add(company["id"])

            rolling_stocks = railway_model.get("rollingStocks")
            if isinstance(rolling_stocks, list):
                for index, rolling_stock in enumerate(rolling_stocks):
                    if not isinstance(rolling_stock, dict):
                        continue
                    company_id = rolling_stock.get("railwayCompanyId")
                    if isinstance(company_id, str) and company_id not in company_ids:
                        errors.append(
                            f"{display_path}: $.railwayModel.rollingStocks[{index}]"
                            f".railwayCompanyId: unknown railway company ID "
                            f"{company_id!r}"
                        )

        declared_ids: list[str] = []
        if isinstance(manufacturer_id, str):
            declared_ids.append(manufacturer_id)

        if isinstance(railway_companies, list):
            for company in railway_companies:
                if isinstance(company, dict) and isinstance(company.get("id"), str):
                    declared_ids.append(company["id"])

        if isinstance(railway_model, dict):
            model_id = railway_model.get("id")
            if isinstance(model_id, str):
                declared_ids.append(model_id)
            rolling_stocks = railway_model.get("rollingStocks")
            if isinstance(rolling_stocks, list):
                for rolling_stock in rolling_stocks:
                    if isinstance(rolling_stock, dict) and isinstance(
                        rolling_stock.get("id"), str
                    ):
                        declared_ids.append(rolling_stock["id"])

        seen: dict[str, int] = {}
        for identifier in declared_ids:
            seen[identifier] = seen.get(identifier, 0) + 1
        for identifier, count in seen.items():
            if count > 1:
                errors.append(
                    f"{display_path}: duplicate ID {identifier!r} found "
                    f"{count} times within the record"
                )

    if errors:
        print("Catalogue validation failed:", file=sys.stderr)
        for error in errors:
            print(f" - {error}", file=sys.stderr)
        return 1

    model_count = sum(1 for _ in MODELS_DIR.rglob("*.json"))
    print(f"Catalogue validation passed ({model_count} model record(s)).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
