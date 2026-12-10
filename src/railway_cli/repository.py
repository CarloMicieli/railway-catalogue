from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Iterable

from .identifiers import (
    id_slug,
    manufacturer_id,
    railway_company_id,
    validate_product_code,
)

SCHEMA_RELATIVE_PATH = Path("schemas/catalogue-model-v1.schema.json")
MODELS_RELATIVE_PATH = Path("models")


class RepositoryError(ValueError):
    pass


class DuplicateFileError(RepositoryError):
    pass


@dataclass(frozen=True)
class Reference:
    id: str
    name: str

    @property
    def slug(self) -> str:
        if self.id.startswith("trn:manufacturer:"):
            return id_slug(self.id, "trn:manufacturer:")
        if self.id.startswith("trn:railway-company:"):
            return id_slug(self.id, "trn:railway-company:")
        raise RepositoryError(f"unsupported reference ID {self.id!r}")

    def as_dict(self) -> dict[str, str]:
        return {"id": self.id, "name": self.name}


class CatalogueRepository:
    def __init__(self, root: Path) -> None:
        self.root = root.resolve()
        self.models_dir = self.root / MODELS_RELATIVE_PATH
        self.schema_path = self.root / SCHEMA_RELATIVE_PATH

    @classmethod
    def discover(cls, start: Path | None = None) -> CatalogueRepository:
        current = (start or Path.cwd()).resolve()
        if current.is_file():
            current = current.parent
        for candidate in (current, *current.parents):
            if (
                (candidate / MODELS_RELATIVE_PATH).is_dir()
                and (candidate / SCHEMA_RELATIVE_PATH).is_file()
            ):
                return cls(candidate)
        raise RepositoryError(
            "could not find a catalogue repository; run this command inside a "
            "checkout containing models/ and schemas/catalogue-model-v1.schema.json"
        )

    def validate_layout(self) -> None:
        if not self.models_dir.is_dir():
            raise RepositoryError(f"models directory not found: {self.models_dir}")
        if not self.schema_path.is_file():
            raise RepositoryError(f"schema not found: {self.schema_path}")

    def documents(self) -> Iterable[tuple[Path, dict[str, Any]]]:
        self.validate_layout()
        for path in sorted(self.models_dir.glob("*/*.json")):
            try:
                value = json.loads(path.read_text(encoding="utf-8"))
            except json.JSONDecodeError as exc:
                raise RepositoryError(
                    f"{path}: invalid JSON at line {exc.lineno}, column {exc.colno}"
                ) from exc
            except UnicodeDecodeError as exc:
                raise RepositoryError(f"{path}: file is not valid UTF-8") from exc
            if not isinstance(value, dict):
                raise RepositoryError(f"{path}: top-level JSON value must be an object")
            yield path, value

    def references(
        self,
    ) -> tuple[dict[str, Reference], dict[str, Reference]]:
        manufacturers: dict[str, Reference] = {}
        companies: dict[str, Reference] = {}
        for path, document in self.documents():
            for key, prefix, target in (
                (
                    "manufacturer",
                    "trn:manufacturer:",
                    manufacturers,
                ),
                (
                    "railwayCompanies",
                    "trn:railway-company:",
                    companies,
                ),
            ):
                raw = document.get(key)
                candidates = raw if isinstance(raw, list) else [raw]
                for candidate in candidates:
                    if not isinstance(candidate, dict):
                        continue
                    identifier = candidate.get("id")
                    name = candidate.get("name")
                    if not isinstance(identifier, str) or not isinstance(name, str):
                        continue
                    reference = Reference(identifier, name)
                    try:
                        slug = id_slug(identifier, prefix)
                    except ValueError as exc:
                        raise RepositoryError(f"{path}: {exc}") from exc
                    previous = target.get(slug)
                    if previous is not None and previous != reference:
                        raise RepositoryError(
                            f"{path}: conflicting reference for {identifier!r}: "
                            f"{previous.name!r} and {name!r}"
                        )
                    target[slug] = reference
        return manufacturers, companies

    def model_and_stock_ids(self) -> set[str]:
        identifiers: set[str] = set()
        for _, document in self.documents():
            model = document.get("railwayModel")
            if not isinstance(model, dict):
                continue
            model_id = model.get("id")
            if isinstance(model_id, str):
                identifiers.add(model_id)
            stocks = model.get("rollingStocks")
            if not isinstance(stocks, list):
                continue
            for stock in stocks:
                if isinstance(stock, dict) and isinstance(stock.get("id"), str):
                    identifiers.add(stock["id"])
        return identifiers

    def find_manufacturer(
        self, value: str, manufacturers: dict[str, Reference] | None = None
    ) -> Reference | None:
        available = manufacturers if manufacturers is not None else self.references()[0]
        normalized = value.strip()
        if normalized.startswith("trn:manufacturer:"):
            normalized = id_slug(normalized, "trn:manufacturer:")
        direct = available.get(normalized.lower())
        if direct is not None:
            return direct
        matches = [
            reference
            for reference in available.values()
            if reference.name.casefold() == normalized.casefold()
        ]
        return matches[0] if len(matches) == 1 else None

    def ensure_unique_reference(
        self,
        slug: str,
        name: str,
        existing: dict[str, Reference],
        *,
        company: bool,
    ) -> Reference:
        matching_name = next(
            (
                reference
                for reference in existing.values()
                if reference.name.casefold() == name.casefold()
            ),
            None,
        )
        if matching_name is not None and matching_name.slug != slug:
            raise RepositoryError(
                f"{'railway company' if company else 'manufacturer'} {name!r} "
                f"already exists as slug {matching_name.slug!r}"
            )
        previous = existing.get(slug)
        reference = Reference(
            railway_company_id(slug) if company else manufacturer_id(slug),
            name,
        )
        if previous is not None:
            if previous.name.casefold() == name.casefold():
                return previous
            raise RepositoryError(
                f"{'railway company' if company else 'manufacturer'} slug "
                f"{slug!r} is already used by {previous.name!r}"
            )
        return reference

    def target_path(self, manufacturer_slug: str, product_code: str) -> Path:
        code = validate_product_code(product_code)
        return self.models_dir / manufacturer_slug / f"{code}.json"

    def save_document(
        self,
        document: dict[str, Any],
        manufacturer_slug: str,
        product_code: str,
    ) -> Path:
        target = self.target_path(manufacturer_slug, product_code)
        if target.exists():
            raise DuplicateFileError(f"refusing to overwrite existing file: {target}")

        target.parent.mkdir(parents=True, exist_ok=True)
        serialized = (
            json.dumps(document, ensure_ascii=False, indent=2, allow_nan=False) + "\n"
        )
        try:
            with target.open("x", encoding="utf-8") as handle:
                handle.write(serialized)
        except FileExistsError as exc:
            raise DuplicateFileError(
                f"refusing to overwrite existing file: {target}"
            ) from exc
        return target
