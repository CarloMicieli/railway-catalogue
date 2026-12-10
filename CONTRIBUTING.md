# Contributing

Contributions are welcome when they add or correct railway model catalogue records using reliable manufacturer, railway, or documented product sources.

## Add or update a record

Create one JSON file at:

```text
models/{manufacturer-slug}/{product-code}.json
```

Use:

- a lowercase ASCII manufacturer slug;
- hyphens when a slug needs multiple words, for example `marklin`, `roco`, or `bemo`;
- the complete product code as a JSON string, including leading zeros and punctuation;
- no extra path directories between `models` and the manufacturer directory.

Preserve existing IDs when updating a record. If a stable manufacturer or railway company ID already exists, do not rename or replace it.

## Required fields

Every record requires:

- `manufacturer.id` and `manufacturer.name`;
- at least one `railwayCompanies` entry with `id` and `name`;
- `railwayModel.id`;
- `railwayModel.manufacturerId`;
- `railwayModel.productCode`;
- `railwayModel.description` containing at least `en` or `it`;
- `railwayModel.scale`;
- `railwayModel.epoch`;
- `railwayModel.category`;
- `railwayModel.powerMethod`.

Rolling stock entries in `railwayModel.rollingStocks` require `railwayCompanyId` and `seriesCode`. A rolling stock railway company ID must reference an entry in `railwayCompanies`.

## Optional fields

Omit optional fields whose values are unknown. Do not guess specifications, technical features, colours, numbers, or dates. Known values may include localised details, delivery or availability information, rolling stock variants, coupling details, technical features, decoder interfaces, and control types.

Use the enum values defined in `schemas/catalogue-model-v1.schema.json`. Product codes are always strings.

## Validation

Install the validator dependencies and run:

```bash
python3 -m venv .venv
source .venv/bin/activate
python3 -m pip install --requirement requirements.txt
python3 scripts/validate-catalogue.py
```

Format model records before committing:

```bash
python3 scripts/format-catalogue.py
python3 scripts/format-catalogue.py --check
```

The formatter uses UTF-8, two-space indentation, and a final newline while
preserving the existing JSON key order.

To validate formatting automatically before each commit, enable the repository's
tracked Git hooks:

```bash
git config core.hooksPath .githooks
```

Pull requests must pass the GitHub Actions validation workflow.
