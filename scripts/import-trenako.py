#!/usr/bin/env python3

from __future__ import annotations

import argparse
import json
import re
import sys
import unicodedata
import uuid
from collections import Counter
from pathlib import Path
from typing import Any


ROOT = Path(__file__).resolve().parent.parent

MANUFACTURER_ALIASES = {
    "bigmodels-mdf": "bigmodels",
    "blackstar": "black-star",
    "le-models": "level",
    "os-kar": "oskar",
    "pi-ra-ta": "pirata",
    "rivarossi-hornby": "rivarossi",
}

RAILWAY_ALIASES = {
    "DB": "db",
    "DB Italia": "db-italia",
    "FS": "fs",
    "FNM": "fnm",
    "Mercitalia": "mercitalia",
    "NS": "ns",
    "OBB": "obb",
    "PRIVAT": "privat",
    "Rail Traction Company": "rtc",
    "SBB": "sbb-cff-ffs",
    "SNCB": "sncb",
    "TRENORD": "trenord",
}

RAILWAY_NAMES = {
    "cisalpino": "Cisalpino",
    "db-italia": "DB Italia",
    "dinazzano-po-tper": "DINAZZANO PO/TPER",
    "fer": "FER",
    "pkp": "PKP",
    "sirti": "SIRTI",
}

CONTROL_TYPES = {
    "DCC": "DCC_FITTED",
    "DCC_READY": "DCC_READY",
    "DCC_SOUND": "DCC_SOUND",
    "NO_DCC": "NO_DCC",
}

SERVICE_LEVELS = {
    "FIRST_CLASS": "FIRST",
    "SECOND_CLASS": "SECOND",
    "THIRD_CLASS": "THIRD",
    "FIRST_AND_SECOND_CLASS": "FIRST_SECOND",
}

ROLLING_STOCK_TYPES = {
    "electric_multiple_unit_type": (
        "electricMultipleUnitType",
        {
            "DRIVING_CAR",
            "HIGH_SPEED_TRAIN",
            "MOTOR_CAR",
            "POWER_CAR",
            "TRAILER_CAR",
            "TRAIN_SET",
        },
    ),
    "emu_type": (
        "emuType",
        {
            "DRIVING_CAR",
            "HIGH_SPEED_TRAIN",
            "MOTOR_CAR",
            "POWER_CAR",
            "TRAILER_CAR",
            "TRAIN_SET",
        },
    ),
    "locomotive_type": (
        "locomotiveType",
        {"DIESEL_LOCOMOTIVE", "ELECTRIC_LOCOMOTIVE", "STEAM_LOCOMOTIVE"},
    ),
    "freight_car_type": (
        "freightCarType",
        {
            "AUTO_TRANSPORT_CARS",
            "BRAKE_WAGON",
            "CLOSED_CARGO_VEHICLE",
            "CONTAINER_CARS",
            "COVERED_FREIGHT_CARS",
            "DEEP_WELL_FLAT_CARS",
            "DUMP_CARS",
            "FLAT_WAGON",
            "GONDOLA",
            "HEAVY_GOODS_WAGONS",
            "HINGED_COVER_WAGONS",
            "HOPPER_WAGON",
            "REFRIGERATOR_CARS",
            "SILO_CONTAINER_CARS",
            "SLIDE_TARPAULIN_WAGON",
            "SLIDING_WALL_BOXCARS",
            "SPECIAL_TRANSPORT",
            "STAKE_WAGONS",
            "SWING_ROOF_WAGON",
            "TANK_CARS",
            "TELESCOPE_HOOD_WAGON",
        },
    ),
    "passenger_car_type": (
        "passengerCarType",
        {
            "BAGGAGE_CAR",
            "BUFFET_CAR",
            "COMBINE_CAR",
            "COMPARTMENT_COACH",
            "DINING_CAR",
            "DOUBLE_DECKER",
            "DOME_CAR",
            "DRIVING_TRAILER",
            "LOUNGE",
            "OBSERVATION",
            "OPEN_COACH",
            "RAILWAY_POST_OFFICE",
            "SLEEPING_CAR",
            "SLEEPERETTE",
        },
    ),
    "railcar_type": (
        "railcarType",
        {"POWER_CAR", "TRAILER_CAR", "TRAILER_BAGGAGE_CAR"},
    ),
}


def slugify(value: str) -> str:
    ascii_value = (
        unicodedata.normalize("NFKD", value)
        .encode("ascii", "ignore")
        .decode("ascii")
        .lower()
    )
    slug = re.sub(r"[^a-z0-9]+", "-", ascii_value).strip("-")
    if not slug:
        raise ValueError(f"cannot create a slug for {value!r}")
    return slug


def product_code(value: str) -> str:
    code = re.sub(r"[/\\:\s]+", "-", value.strip()).strip("-")
    if not code:
        raise ValueError(f"cannot create a product code for {value!r}")
    return code


def localized_text(value: Any) -> dict[str, str]:
    if not isinstance(value, dict):
        return {}
    return {
        language: text
        for language in ("en", "it")
        if isinstance((text := value.get(language)), str) and text
    }


def load_catalogue_references(models_dir: Path) -> tuple[dict[str, str], dict[str, str]]:
    manufacturers: dict[str, str] = {}
    railways: dict[str, str] = {}

    for path in models_dir.rglob("*.json"):
        record = json.loads(path.read_text(encoding="utf-8"))
        manufacturer = record["manufacturer"]
        manufacturers[manufacturer["id"].removeprefix("trn:manufacturer:")] = manufacturer["name"]
        for railway in record["railwayCompanies"]:
            railways[railway["id"].removeprefix("trn:railway-company:")] = railway["name"]

    return manufacturers, railways


def source_manufacturer_names(source_dir: Path) -> dict[str, str]:
    names: Counter[tuple[str, str]] = Counter()
    for path in source_dir.rglob("*.json"):
        relative = path.relative_to(source_dir)
        source = json.loads(path.read_text(encoding="utf-8"))
        names[(relative.parts[0], source["manufacturer"])] += 1

    slugs = {slug for slug, _ in names}
    return {
        slug: max(
            (name for candidate_slug, name in names if candidate_slug == slug),
            key=lambda name: names[(slug, name)],
        )
        for slug in slugs
    }


def railway_slug(value: str) -> str:
    return RAILWAY_ALIASES.get(value, slugify(value))


def railway_reference(
    value: str,
    existing_names: dict[str, str],
) -> dict[str, str]:
    slug = railway_slug(value)
    return {
        "id": f"trn:railway-company:{slug}",
        "name": existing_names.get(slug) or RAILWAY_NAMES.get(slug) or value,
    }


def rolling_stock(
    source: dict[str, Any],
    model_id: str,
    index: int,
    railway_names: dict[str, str],
    fallback_series_code: str,
) -> dict[str, Any]:
    railway = railway_reference(source["railway"], railway_names)
    series_code = (
        source.get("class_name")
        or source.get("type_name")
        or source.get("series")
        or source.get("livery")
        or fallback_series_code
    )
    result: dict[str, Any] = {
        "id": f"trn:rolling-stock:{uuid.uuid5(uuid.NAMESPACE_URL, f'{model_id}:{index}')}",
        "railwayCompanyId": railway["id"],
        "seriesCode": str(series_code),
    }

    for source_key, target_key in (
        ("road_number", "roadNumber"),
        ("livery", "livery"),
        ("friendly_name", "friendlyName"),
        ("series", "series"),
        ("depot", "depot"),
    ):
        value = source.get(source_key)
        if value:
            result[target_key] = value

    for source_key, (target_key, allowed) in ROLLING_STOCK_TYPES.items():
        value = source.get(source_key)
        if value in allowed:
            result[target_key] = value

    service_level = SERVICE_LEVELS.get(source.get("service_level"))
    if service_level:
        result["serviceLevel"] = service_level
    if isinstance(source.get("is_dummy"), bool):
        result["isDummy"] = source["is_dummy"]

    dimensions = source.get("length_over_buffers") or {}
    if isinstance(dimensions.get("millimeters"), (int, float)):
        result["lengthMillimeters"] = dimensions["millimeters"]
    if isinstance(dimensions.get("inches"), (int, float)):
        result["lengthInches"] = dimensions["inches"]

    technical = source.get("technical_specifications") or {}
    if isinstance(technical.get("minimum_radius"), (int, float)):
        result["technicalMinimumRadiusMm"] = technical["minimum_radius"]
    coupling = technical.get("coupling") or {}
    technical_fields = {
        "technicalCouplingSocket": coupling.get("socket"),
        "technicalCouplingCloseCouplers": coupling.get("close_couplers"),
        "technicalCouplingDigitalShunting": coupling.get("digital_shunting"),
        "technicalFlywheelFitted": technical.get("flywheel_fitted"),
        "technicalBodyShell": technical.get("body_shell"),
        "technicalChassis": technical.get("chassis"),
        "technicalInteriorLights": technical.get("interior_lights"),
        "technicalLights": technical.get("lights"),
        "technicalSprungBuffers": technical.get("sprung_buffers"),
        "dccInterface": source.get("dcc_interface"),
    }
    for key, value in technical_fields.items():
        if value:
            result[key] = value

    control = CONTROL_TYPES.get(source.get("control"))
    if control:
        result["control"] = control

    return result


def convert_record(
    source: dict[str, Any],
    source_slug: str,
    manufacturer_name: str,
    railway_names: dict[str, str],
) -> dict[str, Any]:
    manufacturer_slug = MANUFACTURER_ALIASES.get(source_slug, source_slug)
    code = product_code(str(source["item_number"]))
    model_id = f"trn:railway-model:{manufacturer_slug}:{code}"
    description = localized_text(source.get("description"))
    if not description:
        description = {"en": f"{manufacturer_name} railway model {code}"}

    epoch = str(source["epoch"])
    if epoch == "V+VI":
        epoch = "V/VI"
    if epoch == "/":
        raise ValueError("unknown epoch")

    railway_companies: list[dict[str, str]] = []
    seen_railways: set[str] = set()
    for stock in source["rolling_stocks"]:
        reference = railway_reference(stock["railway"], railway_names)
        if reference["id"] not in seen_railways:
            railway_companies.append(reference)
            seen_railways.add(reference["id"])

    model: dict[str, Any] = {
        "id": model_id,
        "manufacturerId": f"trn:manufacturer:{manufacturer_slug}",
        "productCode": code,
        "description": description,
        "scale": source["scale"],
        "epoch": epoch,
        "category": source["category"],
        "powerMethod": source["power_method"],
        "rollingStocks": [
            rolling_stock(stock, model_id, index, railway_names, code)
            for index, stock in enumerate(source["rolling_stocks"])
        ],
    }
    details = localized_text(source.get("details"))
    if details:
        model["details"] = details
    if source.get("delivery_date"):
        model["deliveryDate"] = str(source["delivery_date"]).strip()
    if source.get("availability_status"):
        model["availabilityStatus"] = source["availability_status"]

    return {
        "manufacturer": {
            "id": f"trn:manufacturer:{manufacturer_slug}",
            "name": manufacturer_name,
        },
        "railwayCompanies": railway_companies,
        "railwayModel": model,
    }


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Import missing railway models from a Trenako catalog_items directory."
    )
    parser.add_argument("source", type=Path, help="Path to Trenako dataset/catalog_items")
    parser.add_argument(
        "--models",
        type=Path,
        default=ROOT / "models",
        help="Target models directory (default: repository models directory)",
    )
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    source_dir = args.source.resolve()
    models_dir = args.models.resolve()
    if not source_dir.is_dir():
        print(f"Error: source directory does not exist: {source_dir}", file=sys.stderr)
        return 2

    models_dir.mkdir(parents=True, exist_ok=True)
    manufacturer_names, railway_names = load_catalogue_references(models_dir)
    source_names = source_manufacturer_names(source_dir)
    counts: Counter[str] = Counter()

    candidates: dict[tuple[str, str], tuple[Path, dict[str, Any]]] = {}
    for source_path in sorted(source_dir.rglob("*.json")):
        source = json.loads(source_path.read_text(encoding="utf-8"))
        source_slug = source_path.relative_to(source_dir).parts[0]
        manufacturer_slug = MANUFACTURER_ALIASES.get(source_slug, source_slug)
        code = product_code(str(source["item_number"]))
        identity = (manufacturer_slug, code)
        if identity in candidates:
            counts["duplicate_sources"] += 1
            continue
        candidates[identity] = (source_path, source)

    for (manufacturer_slug, code), (source_path, source) in candidates.items():
        output_path = models_dir / manufacturer_slug / f"{code}.json"
        if output_path.exists():
            counts["skipped_existing"] += 1
            continue

        source_slug = source_path.relative_to(source_dir).parts[0]
        manufacturer_name = manufacturer_names.get(manufacturer_slug) or source_names[source_slug]
        try:
            record = convert_record(
                source,
                source_slug,
                manufacturer_name,
                railway_names,
            )
        except (KeyError, TypeError, ValueError) as exc:
            counts["skipped_invalid"] += 1
            print(f"Skipped {source_path}: {exc}", file=sys.stderr)
            continue

        output_path.parent.mkdir(parents=True, exist_ok=True)
        output_path.write_text(
            json.dumps(record, ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )
        counts["imported"] += 1

    print(
        "Imported {imported} model(s); skipped {skipped_existing} existing, "
        "{duplicate_sources} duplicate source, and {skipped_invalid} invalid.".format(
            imported=counts["imported"],
            skipped_existing=counts["skipped_existing"],
            duplicate_sources=counts["duplicate_sources"],
            skipped_invalid=counts["skipped_invalid"],
        )
    )
    return 1 if counts["skipped_invalid"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
