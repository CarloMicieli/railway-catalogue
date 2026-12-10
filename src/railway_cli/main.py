from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import questionary

from .catalogue import application_issues, build_document
from .prompts import (
    WizardCancelled,
    correction_action,
    manufacturer,
    model_values,
    review_action,
    rolling_stocks,
)
from .repository import (
    CatalogueRepository,
    DuplicateFileError,
    RepositoryError,
)
from .schema import CatalogueSchema, ValidationIssue


def create_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="railway-model",
        description="Create railway catalogue JSON documents interactively.",
    )
    commands = parser.add_subparsers(dest="command", required=True)
    create = commands.add_parser(
        "create",
        help="start the interactive catalogue document wizard",
    )
    create.add_argument(
        "--manufacturer",
        metavar="SLUG",
        help="use an existing manufacturer slug or full manufacturer ID",
    )
    return parser


def _display_issues(issues: list[ValidationIssue]) -> None:
    questionary.print("\nThe document needs correction:", style="bold fg:ansired")
    for issue in issues:
        questionary.print(f" - {issue}", style="fg:ansired")


def run_create(repository: CatalogueRepository, supplied_manufacturer: str | None) -> Path:
    repository.validate_layout()
    schema = CatalogueSchema.load(repository.schema_path)
    manufacturer_refs, company_refs = repository.references()
    existing_model_and_stock_ids = repository.model_and_stock_ids()
    selected_manufacturer = manufacturer(
        repository,
        schema,
        manufacturer_refs,
        supplied_manufacturer,
    )
    values = model_values(schema)
    stocks, used_companies = rolling_stocks(
        repository,
        schema,
        company_refs,
        str(values["category"]),
    )

    while True:
        document = build_document(
            selected_manufacturer.as_dict(),
            selected_manufacturer.slug,
            [company.as_dict() for company in used_companies],
            values,
            stocks,
        )
        issues = [*schema.validate_document(document), *application_issues(document)]
        target = repository.target_path(
            selected_manufacturer.slug,
            str(values["productCode"]),
        )
        if target.exists():
            issues.append(
                ValidationIssue(
                    ("railwayModel", "productCode"),
                    f"target file already exists: {target}",
                )
            )
        model = document["railwayModel"]
        identifiers = [str(model["id"])]
        identifiers.extend(
            str(stock["id"])
            for stock in model.get("rollingStocks", [])
            if isinstance(stock, dict) and "id" in stock
        )
        for identifier in identifiers:
            if identifier in existing_model_and_stock_ids:
                field: tuple[str | int, ...] = ("railwayModel", "id")
                if identifier != model["id"]:
                    field = ("railwayModel", "rollingStocks")
                issues.append(
                    ValidationIssue(field, f"identifier already exists: {identifier}")
                )

        if issues:
            _display_issues(issues)
            action = correction_action()
        else:
            action = review_action(
                json.dumps(
                    document,
                    ensure_ascii=False,
                    indent=2,
                    allow_nan=False,
                )
                + "\n"
            )

        if action == "cancel":
            raise WizardCancelled
        if action == "save":
            try:
                saved = repository.save_document(
                    document,
                    selected_manufacturer.slug,
                    str(values["productCode"]),
                )
            except DuplicateFileError as exc:
                _display_issues(
                    [ValidationIssue(("railwayModel", "productCode"), str(exc))]
                )
                values = model_values(schema, values)
                continue
            questionary.print(
                f"\nCreated {saved.relative_to(repository.root)}",
                style="bold fg:ansigreen",
            )
            return saved
        if action == "manufacturer":
            selected_manufacturer = manufacturer(
                repository, schema, manufacturer_refs
            )
            continue
        if action == "model":
            values = model_values(schema, values)
            continue
        if action == "stocks":
            stocks, used_companies = rolling_stocks(
                repository,
                schema,
                company_refs,
                str(values["category"]),
            )
            continue
        raise RuntimeError(f"unexpected review action {action!r}")


def app() -> int:
    parser = create_parser()
    arguments = parser.parse_args()
    if arguments.command != "create":
        parser.error(f"unknown command {arguments.command!r}")

    try:
        repository = CatalogueRepository.discover(Path.cwd())
        run_create(repository, arguments.manufacturer)
    except WizardCancelled:
        questionary.print("Cancelled; no document was saved.")
        return 130
    except (RepositoryError, ValueError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(app())
