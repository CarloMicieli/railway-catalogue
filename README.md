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
models/roco/73241.json
```

When published with GitHub Pages, a model is available at:

```text
https://{github-username}.github.io/railway-catalogue/models/roco/73241.json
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
    "id": "trn:manufacturer:roco",
    "name": "Roco"
  },
  "railwayCompanies": [
    {
      "id": "trn:railway-company:db",
      "name": "Deutsche Bahn"
    }
  ],
  "railwayModel": {
    "id": "trn:railway-model:roco:73241",
    "manufacturerId": "trn:manufacturer:roco",
    "productCode": "73241",
    "description": {
      "en": "Illustrative sample: electric locomotive BR 185"
    },
    "scale": "H0",
    "epoch": "VI",
    "category": "LOCOMOTIVES",
    "powerMethod": "DC",
    "rollingStocks": [
      {
        "railwayCompanyId": "trn:railway-company:db",
        "seriesCode": "BR 185",
        "locomotiveType": "ELECTRIC_LOCOMOTIVE"
      }
    ]
  }
}
```

The `models/roco/73241.json` record is illustrative sample data, not verified Roco manufacturer information.

Product codes are JSON strings so that leading zeros and manufacturer-specific formatting are preserved. The format is versioned by `schemas/catalogue-model-v1.schema.json`; it does not add a version field to every record.

## Local validation

Python 3.9 or later is recommended.

```bash
python3 -m venv .venv
source .venv/bin/activate
python3 -m pip install --requirement requirements.txt
python3 scripts/validate-catalogue.py
```

The validator discovers every JSON file under `models/`, checks it against the JSON Schema, and runs cross-record checks for paths, identifiers, filenames, and references.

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

GitHub Actions runs `scripts/validate-catalogue.py` for pushes to `main` and pull requests that change models, schemas, validation scripts, or the workflow.
