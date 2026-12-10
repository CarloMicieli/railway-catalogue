# Railway Model Catalogue

This repository is a static catalogue of railway model records. It is intended to be served directly by GitHub Pages and consumed by **Rusty Shed**, a Tauri desktop application with a Rust backend and Svelte frontend.

The catalogue uses JSON files and JSON Schema. It has no backend, database, build system, or static-site generator.

## Model URLs

Each model is stored at:

```text
models/{manufacturer-slug}/{product-code}.json
```

For example:

```text
models/roco/{product-code}.json
```

When published with GitHub Pages, a model is available at:

```text
https://{github-username}.github.io/railway-catalogue/models/roco/{product-code}.json
```

Rusty Shed should use the `/models` directory as its catalogue base URL:

```text
https://{github-username}.github.io/railway-catalogue/models
```

It appends `/{manufacturer-slug}/{product-code}.json` to retrieve a record.

## Catalogue response

A catalogue record has a manufacturer reference, railway company references, and a railway model:

```json
{
  "manufacturer": {
    "id": "trn:manufacturer:{manufacturer-slug}",
    "name": "Manufacturer display name"
  },
  "railwayCompanies": [
    {
      "id": "trn:railway-company:{company-slug}",
      "name": "Railway company display name"
    }
  ],
  "railwayModel": {
    "id": "trn:railway-model:{manufacturer-slug}:{product-code}",
    "manufacturerId": "trn:manufacturer:{manufacturer-slug}",
    "productCode": "{product-code}",
    "description": {
      "en": "Localized model description"
    },
    "scale": "H0",
    "epoch": "VI",
    "category": "LOCOMOTIVES",
    "powerMethod": "DC",
    "rollingStocks": [
      {
        "railwayCompanyId": "trn:railway-company:{company-slug}",
        "seriesCode": "Series code",
        "locomotiveType": "ELECTRIC_LOCOMOTIVE"
      }
    ]
  }
}
```

Product codes are JSON strings so that leading zeros and manufacturer-specific formatting are preserved. The format is versioned by `schemas/catalogue-model-v1.schema.json`; it does not add a version field to every record.

## Create a record interactively

The catalogue CLI requires Python 3.11 or newer. Install it from the repository
root:

```bash
python3 -m venv .venv
source .venv/bin/activate
python3 -m pip install --editable .
```

Run the creation wizard:

```bash
railway-model create
```

To skip selection for a manufacturer that already exists in the catalogue:

```bash
railway-model create --manufacturer bigmodels
```

Run the CLI test suite with:

```bash
python3 -m unittest discover -s tests -v
```

The command derives existing manufacturers and railway companies from the JSON
records. It can create new references during the wizard, validates the result
against `schemas/catalogue-model-v1.schema.json`, shows the complete document
for review, and only writes it after confirmation. New records are saved under
`models/{manufacturer-slug}/{product-code}.json`; an existing file is never
overwritten.

Run the CLI from this repository (or a subdirectory of it), because it creates
records in the checkout that contains `models/` and the schema. Press
<kbd>Ctrl+C</kbd> at a prompt to cancel without saving.

## Local validation

Python 3.9 or later is recommended.

```bash
python3 -m venv .venv
source .venv/bin/activate
python3 -m pip install --requirement requirements.txt
python3 scripts/format-catalogue.py --check
python3 scripts/validate-catalogue.py
```

The validator discovers every JSON file under `models/`, checks it against the JSON Schema, and runs cross-record checks for paths, identifiers, filenames, and references.
The formatting check enforces two-space-indented UTF-8 JSON with a final newline
without changing key order. To apply that format, run
`python3 scripts/format-catalogue.py`.

Enable the tracked pre-commit hook to check staged model files automatically:

```bash
git config core.hooksPath .githooks
```

## Enable GitHub Pages

1. Open the repository **Settings**.
2. Navigate to **Pages**.
3. Under **Build and deployment**, select **Deploy from a branch**.
4. Select the `main` branch.
5. Select `/ (root)` as the folder.
6. Save.

GitHub Pages then publishes the repository directly without a build step. Replace `{github-username}` with the repository owner's actual GitHub username when configuring Rusty Shed.

For example, a repository owned by `someone` is published at:

```text
https://someone.github.io/railway-catalogue/
```

Its model catalogue base URL is:

```text
https://someone.github.io/railway-catalogue/models
```

## Validation workflow

GitHub Actions runs `scripts/format-catalogue.py --check` and
`scripts/validate-catalogue.py` for pushes to `main` and pull requests that
change models, schemas, validation scripts, Git hooks, or the workflow.
