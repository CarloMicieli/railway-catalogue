from __future__ import annotations

import math
import re
from typing import Any, Callable

import questionary
from questionary import Choice

from .identifiers import rolling_stock_id, slugify, validate_product_code
from .repository import CatalogueRepository, Reference, RepositoryError
from .schema import CatalogueSchema

NEW_REFERENCE = object()
SKIP = object()


class WizardCancelled(Exception):
    pass


def ask(question: Any) -> Any:
    try:
        answer = question.ask()
    except KeyboardInterrupt as exc:
        raise WizardCancelled from exc
    if answer is None:
        raise WizardCancelled
    return answer


def heading(title: str) -> None:
    questionary.print(f"\n{title}", style="bold fg:ansicyan")


def label(value: str) -> str:
    words = re.sub(r"(?<!^)(?=[A-Z])", " ", value).replace("_", " ")
    return words[0].upper() + words[1:] if words else value


def text(
    message: str,
    *,
    required: bool = False,
    default: str = "",
    validate: Callable[[str], str | bool] | None = None,
) -> str:
    def validator(value: str) -> str | bool:
        stripped = value.strip()
        if required and not stripped:
            return "This value is required."
        if validate is not None and stripped:
            return validate(stripped)
        return True

    result = str(ask(questionary.text(message, default=default, validate=validator)))
    return result.strip()


def schema_validator(
    schema: CatalogueSchema, *path: str
) -> Callable[[str], str | bool]:
    def validate(value: str) -> str | bool:
        issues = schema.validate_value(value, *path)
        return True if not issues else issues[0].message

    return validate


def schema_text(
    schema: CatalogueSchema,
    message: str,
    path: tuple[str, ...],
    *,
    required: bool = False,
    default: str = "",
) -> str:
    return text(
        message,
        required=required,
        default=default,
        validate=schema_validator(schema, *path),
    )


def select(
    message: str,
    choices: list[Choice],
    *,
    default: Any = None,
) -> Any:
    default_choice = None
    for choice in choices:
        if choice.value == default:
            default_choice = choice.value
            break
    return ask(
        questionary.select(
            message,
            choices=choices,
            default=default_choice,
        )
    )


def select_enum(
    schema: CatalogueSchema,
    message: str,
    path: tuple[str, ...],
    *,
    optional: bool = False,
    default: str | None = None,
) -> str | None:
    choices = [Choice(value, value) for value in schema.enum(*path)]
    if optional:
        choices.insert(0, Choice("Skip", SKIP))
    value = select(message, choices, default=default)
    return None if value is SKIP else value


def number(
    schema: CatalogueSchema,
    message: str,
    path: tuple[str, ...],
    *,
    default: float | None = None,
) -> float | None:
    result = text(
        message,
        default="" if default is None else str(default),
        validate=lambda raw: _validate_number(schema, raw, path),
    )
    return None if not result else float(result)


def _validate_number(
    schema: CatalogueSchema, value: str, path: tuple[str, ...]
) -> str | bool:
    try:
        parsed = float(value)
    except ValueError:
        return "Enter a valid number."
    if not math.isfinite(parsed):
        return "Enter a finite number."
    issues = schema.validate_value(parsed, *path)
    return True if not issues else issues[0].message


def confirmation(message: str, *, default: bool = False) -> bool:
    return bool(ask(questionary.confirm(message, default=default)))


def _slug_validator(
    schema: CatalogueSchema,
    existing: dict[str, Reference],
    *,
    company: bool,
    current: str | None = None,
) -> Callable[[str], str | bool]:
    prefix = "trn:railway-company:" if company else "trn:manufacturer:"
    path = (
        ("railwayCompanies", "items", "id")
        if company
        else ("manufacturer", "id")
    )

    def validate(slug: str) -> str | bool:
        try:
            normalized = slugify(slug)
        except ValueError as exc:
            return str(exc)
        if normalized != slug:
            return f"Use the normalized slug {normalized!r}."
        issues = schema.validate_value(prefix + slug, *path)
        if issues:
            return issues[0].message
        previous = existing.get(slug)
        if previous is not None and slug != current:
            return f"Slug is already used by {previous.name!r}."
        return True

    return validate


def new_reference(
    repository: CatalogueRepository,
    schema: CatalogueSchema,
    existing: dict[str, Reference],
    *,
    company: bool,
) -> Reference:
    kind = "railway company" if company else "manufacturer"
    heading(f"New {kind}")
    path = ("railwayCompanies", "items", "name") if company else ("manufacturer", "name")
    name = text(
        f"{label(kind)} name:",
        required=True,
        validate=_reference_name_validator(schema, path, existing, kind),
    )
    slug = text(
        f"{label(kind)} slug:",
        required=True,
        default=slugify(name),
        validate=_slug_validator(schema, existing, company=company),
    )
    return repository.ensure_unique_reference(
        slug,
        name,
        existing,
        company=company,
    )


def _reference_name_validator(
    schema: CatalogueSchema,
    path: tuple[str, ...],
    existing: dict[str, Reference],
    kind: str,
) -> Callable[[str], str | bool]:
    validate_schema = schema_validator(schema, *path)

    def validate(name: str) -> str | bool:
        schema_result = validate_schema(name)
        if schema_result is not True:
            return schema_result
        matching = next(
            (
                reference
                for reference in existing.values()
                if reference.name.casefold() == name.casefold()
            ),
            None,
        )
        if matching is not None:
            return (
                f"This {kind} already exists as {matching.name!r} "
                f"({matching.slug}); select it instead."
            )
        return True

    return validate


def manufacturer(
    repository: CatalogueRepository,
    schema: CatalogueSchema,
    manufacturers: dict[str, Reference],
    supplied: str | None = None,
) -> Reference:
    heading("Manufacturer")
    if supplied is not None:
        found = repository.find_manufacturer(supplied, manufacturers)
        if found is None:
            raise RepositoryError(
                f"unknown manufacturer {supplied!r}; create it in the interactive wizard"
            )
        questionary.print(f"Using {found.name} ({found.slug})")
        return found

    choices = [
        Choice(f"{reference.name} ({reference.slug})", reference.slug)
        for reference in sorted(
            manufacturers.values(), key=lambda item: item.name.casefold()
        )
    ]
    choices.append(Choice("+ Create a new manufacturer", NEW_REFERENCE))
    selected = select("Select the manufacturer:", choices)
    if selected is NEW_REFERENCE:
        created = new_reference(
            repository, schema, manufacturers, company=False
        )
        manufacturers[created.slug] = created
        return created
    return manufacturers[selected]


def railway_company(
    repository: CatalogueRepository,
    schema: CatalogueSchema,
    companies: dict[str, Reference],
) -> Reference:
    choices = [
        Choice(f"{reference.name} ({reference.slug})", reference.slug)
        for reference in sorted(companies.values(), key=lambda item: item.name.casefold())
    ]
    choices.append(Choice("+ Create a new railway company", NEW_REFERENCE))
    selected = select("Select the railway company:", choices)
    if selected is NEW_REFERENCE:
        created = new_reference(repository, schema, companies, company=True)
        companies[created.slug] = created
        return created
    return companies[selected]


def model_values(
    schema: CatalogueSchema,
    defaults: dict[str, Any] | None = None,
) -> dict[str, Any]:
    defaults = defaults or {}
    heading("Railway model")

    default_code = str(defaults.get("productCode", ""))
    product_code = text(
        "Product code:",
        required=True,
        default=default_code,
        validate=lambda value: _validate_product_code(schema, value),
    )

    descriptions = {
        "it": schema_text(
            schema,
            "Description (Italian):",
            ("railwayModel", "description", "it"),
            required=True,
            default=str(defaults.get("description", {}).get("it", "")),
        )
    }
    description_en = schema_text(
        schema,
        "Description (English, optional):",
        ("railwayModel", "description", "en"),
        default=str(defaults.get("description", {}).get("en", "")),
    )
    if description_en:
        descriptions["en"] = description_en

    details: dict[str, str] = {}
    details_it = schema_text(
        schema,
        "Details (Italian, optional):",
        ("railwayModel", "details", "it"),
        default=str(defaults.get("details", {}).get("it", "")),
    )
    details_en = schema_text(
        schema,
        "Details (English, optional):",
        ("railwayModel", "details", "en"),
        default=str(defaults.get("details", {}).get("en", "")),
    )
    if details_it:
        details["it"] = details_it
    if details_en:
        details["en"] = details_en

    result: dict[str, Any] = {
        "productCode": product_code,
        "description": descriptions,
        "scale": select_enum(
            schema,
            "Scale:",
            ("railwayModel", "scale"),
            default=defaults.get("scale"),
        ),
        "epoch": schema_text(
            schema,
            "Epoch:",
            ("railwayModel", "epoch"),
            required=True,
            default=str(defaults.get("epoch", "")),
        ),
        "category": select_enum(
            schema,
            "Category:",
            ("railwayModel", "category"),
            default=defaults.get("category"),
        ),
        "powerMethod": select_enum(
            schema,
            "Power method:",
            ("railwayModel", "powerMethod"),
            default=defaults.get("powerMethod"),
        ),
    }
    if details:
        result["details"] = details
    for field, prompt, path in (
        (
            "deliveryDate",
            "Delivery date (optional):",
            ("railwayModel", "deliveryDate"),
        ),
        (
            "image",
            "Image (optional):",
            ("railwayModel", "image"),
        ),
    ):
        value = schema_text(
            schema,
            prompt,
            path,
            default=str(defaults.get(field, "")),
        )
        if value:
            result[field] = value
    availability = select_enum(
        schema,
        "Availability status (optional):",
        ("railwayModel", "availabilityStatus"),
        optional=True,
        default=defaults.get("availabilityStatus"),
    )
    if availability is not None:
        result["availabilityStatus"] = availability
    return result


def _validate_product_code(schema: CatalogueSchema, value: str) -> str | bool:
    try:
        value = validate_product_code(value)
    except ValueError as exc:
        return str(exc)
    issues = schema.validate_value(value, "railwayModel", "productCode")
    return True if not issues else issues[0].message


def rolling_stocks(
    repository: CatalogueRepository,
    schema: CatalogueSchema,
    companies: dict[str, Reference],
    category: str,
) -> tuple[list[dict[str, Any]], list[Reference]]:
    result: list[dict[str, Any]] = []
    used: dict[str, Reference] = {}
    heading("Rolling stocks")
    if not confirmation("Add rolling stocks?", default=True):
        return result, []

    while True:
        company = railway_company(repository, schema, companies)
        stock: dict[str, Any] = {
            "id": rolling_stock_id(),
            "railwayCompanyId": company.id,
            "seriesCode": schema_text(
                schema,
                "Series code:",
                ("railwayModel", "rollingStocks", "items", "seriesCode"),
                required=True,
            ),
        }
        used[company.id] = company
        heading(f"Rolling stock {len(result) + 1}")
        for field, prompt in (
            ("roadNumber", "Road number (optional):"),
            ("livery", "Livery (optional):"),
            ("friendlyName", "Friendly name (optional):"),
            ("series", "Series (optional):"),
            ("depot", "Depot (optional):"),
        ):
            value = schema_text(
                schema,
                prompt,
                ("railwayModel", "rollingStocks", "items", field),
            )
            if value:
                stock[field] = value

        category_fields = {
            "LOCOMOTIVES": ("locomotiveType", "Locomotive type (optional):"),
            "FREIGHT_CARS": ("freightCarType", "Freight car type (optional):"),
            "PASSENGER_CARS": (
                "passengerCarType",
                "Passenger car type (optional):",
            ),
            "ELECTRIC_MULTIPLE_UNITS": (
                "electricMultipleUnitType",
                "Electric multiple-unit type (optional):",
            ),
            "RAILCARS": ("railcarType", "Railcar type (optional):"),
        }
        category_field = category_fields.get(category)
        if category_field is not None:
            field, prompt = category_field
            value = select_enum(
                schema,
                prompt,
                ("railwayModel", "rollingStocks", "items", field),
                optional=True,
            )
            if value is not None:
                stock[field] = value
        if category == "PASSENGER_CARS":
            service_level = select_enum(
                schema,
                "Service level (optional):",
                ("railwayModel", "rollingStocks", "items", "serviceLevel"),
                optional=True,
            )
            if service_level is not None:
                stock["serviceLevel"] = service_level

        stock["isDummy"] = confirmation("Is this a dummy/non-powered unit?", default=False)
        if confirmation("Add technical specifications?", default=False):
            add_technical_fields(schema, stock)
        if confirmation("Add control information?", default=False):
            add_control_fields(schema, stock)
        result.append(stock)

        if not confirmation("Add another rolling stock?", default=False):
            break
    return result, list(used.values())


def add_technical_fields(
    schema: CatalogueSchema, stock: dict[str, Any]
) -> None:
    for field, prompt in (
        ("length", "Length (optional):"),
        ("lengthInches", "Length in inches (optional):"),
        ("lengthMillimeters", "Length in millimeters (optional):"),
        ("technicalMinimumRadiusMm", "Minimum radius in mm (optional):"),
    ):
        value = number(
            schema,
            prompt,
            ("railwayModel", "rollingStocks", "items", field),
        )
        if value is not None:
            stock[field] = value
    for field in (
        "technicalCouplingSocket",
        "technicalCouplingCloseCouplers",
        "technicalCouplingDigitalShunting",
        "technicalFlywheelFitted",
        "technicalBodyShell",
        "technicalChassis",
        "technicalInteriorLights",
        "technicalLights",
        "technicalSprungBuffers",
    ):
        value = select_enum(
            schema,
            f"{label(field)} (optional):",
            ("railwayModel", "rollingStocks", "items", field),
            optional=True,
        )
        if value is not None:
            stock[field] = value


def add_control_fields(schema: CatalogueSchema, stock: dict[str, Any]) -> None:
    for field, prompt in (
        ("dccInterface", "DCC interface (optional):"),
        ("control", "Control (optional):"),
    ):
        value = select_enum(
            schema,
            prompt,
            ("railwayModel", "rollingStocks", "items", field),
            optional=True,
        )
        if value is not None:
            stock[field] = value


def review_action(document_json: str) -> str:
    heading("Review")
    questionary.print(document_json)
    choices = [
        Choice("Save document", "save"),
        Choice("Edit railway model", "model"),
        Choice("Edit rolling stocks", "stocks"),
        Choice("Edit manufacturer", "manufacturer"),
        Choice("Cancel", "cancel"),
    ]
    return str(select("What would you like to do?", choices, default="save"))


def correction_action() -> str:
    choices = [
        Choice("Edit railway model", "model"),
        Choice("Edit rolling stocks", "stocks"),
        Choice("Edit manufacturer", "manufacturer"),
        Choice("Cancel", "cancel"),
    ]
    return str(select("Choose a section to correct:", choices))
