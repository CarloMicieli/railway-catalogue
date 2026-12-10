from __future__ import annotations

import re
import unicodedata
import uuid


def slugify(value: str) -> str:
    ascii_value = (
        unicodedata.normalize("NFKD", value)
        .encode("ascii", "ignore")
        .decode("ascii")
        .lower()
    )
    slug = re.sub(r"[^a-z0-9]+", "-", ascii_value).strip("-")
    if not slug:
        raise ValueError("value must contain at least one letter or number")
    return slug


def validate_product_code(value: str) -> str:
    code = value.strip()
    if not code:
        raise ValueError("product code is required")
    if code in {".", ".."} or any(character in code for character in "/\\:"):
        raise ValueError("product code cannot contain '/', '\\', or ':'")
    if any(character.isspace() for character in code):
        raise ValueError("product code cannot contain whitespace")
    return code


def manufacturer_id(slug: str) -> str:
    return f"trn:manufacturer:{slug}"


def railway_company_id(slug: str) -> str:
    return f"trn:railway-company:{slug}"


def railway_model_id(manufacturer_slug: str, product_code: str) -> str:
    return f"trn:railway-model:{manufacturer_slug}:{validate_product_code(product_code)}"


def rolling_stock_id() -> str:
    return f"trn:rolling-stock:{uuid.uuid4()}"


def id_slug(identifier: str, prefix: str) -> str:
    if not identifier.startswith(prefix):
        raise ValueError(f"expected identifier beginning with {prefix!r}")
    slug = identifier.removeprefix(prefix)
    if not re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", slug):
        raise ValueError(f"invalid identifier slug {slug!r}")
    return slug
