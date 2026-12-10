from __future__ import annotations

from typing import Any, Mapping, Sequence

from .identifiers import railway_model_id, validate_product_code
from .schema import ValidationIssue

CATEGORY_FIELDS: dict[str, str | None] = {
    "LOCOMOTIVES": "locomotiveType",
    "PASSENGER_CARS": "passengerCarType",
    "FREIGHT_CARS": "freightCarType",
    "ELECTRIC_MULTIPLE_UNITS": "electricMultipleUnitType",
    "RAILCARS": "railcarType",
    "TRAIN_SETS": None,
    "STARTER_SETS": None,
}

TYPE_FIELDS = frozenset(field for field in CATEGORY_FIELDS.values() if field)


def category_type_field(category: str) -> str | None:
    return CATEGORY_FIELDS.get(category)


def build_document(
    manufacturer: Mapping[str, str],
    manufacturer_slug: str,
    companies: Sequence[Mapping[str, str]],
    model_values: Mapping[str, Any],
    rolling_stocks: Sequence[Mapping[str, Any]],
) -> dict[str, Any]:
    product_code = validate_product_code(str(model_values["productCode"]))
    model = {
        "id": railway_model_id(manufacturer_slug, product_code),
        "manufacturerId": manufacturer["id"],
        "productCode": product_code,
        **dict(model_values),
        "rollingStocks": [dict(stock) for stock in rolling_stocks],
    }
    model["id"] = railway_model_id(manufacturer_slug, product_code)
    model["manufacturerId"] = manufacturer["id"]

    return {
        "manufacturer": dict(manufacturer),
        "railwayCompanies": [dict(company) for company in companies],
        "railwayModel": model,
    }


def application_issues(document: Mapping[str, Any]) -> list[ValidationIssue]:
    issues: list[ValidationIssue] = []
    manufacturer = document.get("manufacturer")
    model = document.get("railwayModel")
    companies = document.get("railwayCompanies")

    if isinstance(manufacturer, Mapping) and isinstance(model, Mapping):
        manufacturer_id = manufacturer.get("id")
        if model.get("manufacturerId") != manufacturer_id:
            issues.append(
                ValidationIssue(
                    ("railwayModel", "manufacturerId"),
                    "must match the document manufacturer ID",
                )
            )

        product_code = model.get("productCode")
        if isinstance(product_code, str):
            try:
                validate_product_code(product_code)
            except ValueError as exc:
                issues.append(
                    ValidationIssue(("railwayModel", "productCode"), str(exc))
                )
            if isinstance(manufacturer_id, str):
                slug = manufacturer_id.removeprefix("trn:manufacturer:")
                try:
                    expected_model_id = railway_model_id(slug, product_code)
                except ValueError:
                    pass
                else:
                    if model.get("id") != expected_model_id:
                        issues.append(
                            ValidationIssue(
                                ("railwayModel", "id"),
                                "does not match the manufacturer and product code",
                            )
                        )

    company_ids = {
        company["id"]
        for company in companies or []
        if isinstance(company, Mapping) and isinstance(company.get("id"), str)
    }
    declared_ids: list[str] = []
    if isinstance(manufacturer, Mapping) and isinstance(manufacturer.get("id"), str):
        declared_ids.append(manufacturer["id"])
    if isinstance(companies, Sequence):
        declared_ids.extend(
            company["id"]
            for company in companies
            if isinstance(company, Mapping) and isinstance(company.get("id"), str)
        )
    if isinstance(model, Mapping):
        if isinstance(model.get("id"), str):
            declared_ids.append(model["id"])
        stocks = model.get("rollingStocks")
        if isinstance(stocks, Sequence):
            for index, stock in enumerate(stocks):
                if not isinstance(stock, Mapping):
                    continue
                company_id = stock.get("railwayCompanyId")
                if isinstance(company_id, str) and company_id not in company_ids:
                    issues.append(
                        ValidationIssue(
                            (
                                "railwayModel",
                                "rollingStocks",
                                index,
                                "railwayCompanyId",
                            ),
                            f"unknown railway company ID {company_id!r}",
                        )
                    )
                if isinstance(stock.get("id"), str):
                    declared_ids.append(stock["id"])

                category = model.get("category")
                expected_field = (
                    category_type_field(category) if isinstance(category, str) else None
                )
                for field in TYPE_FIELDS:
                    if field in stock and field != expected_field:
                        issues.append(
                            ValidationIssue(
                                ("railwayModel", "rollingStocks", index, field),
                                f"is not applicable to category {category!r}",
                            )
                        )
                if expected_field == "passengerCarType" and "serviceLevel" in stock:
                    continue
                if "serviceLevel" in stock and category != "PASSENGER_CARS":
                    issues.append(
                        ValidationIssue(
                            ("railwayModel", "rollingStocks", index, "serviceLevel"),
                            f"is not applicable to category {category!r}",
                        )
                    )

    counts: dict[str, int] = {}
    for identifier in declared_ids:
        counts[identifier] = counts.get(identifier, 0) + 1
    for identifier, count in counts.items():
        if count > 1:
            issues.append(
                ValidationIssue((), f"duplicate identifier {identifier!r} ({count} uses)")
            )
    return issues
