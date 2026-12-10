from __future__ import annotations

import unittest

from railway_cli.catalogue import (
    application_issues,
    build_document,
    category_type_field,
)


class CatalogueDocumentTests(unittest.TestCase):
    def test_build_document_derives_record_ids_and_rolling_stock_container(self) -> None:
        document = build_document(
            {"id": "trn:manufacturer:example", "name": "Example"},
            "example",
            [{"id": "trn:railway-company:fs", "name": "FS"}],
            {
                "productCode": "ABC-1",
                "description": {"it": "Modello"},
                "scale": "H0",
                "epoch": "IVb",
                "category": "LOCOMOTIVES",
                "powerMethod": "DC",
            },
            [
                {
                    "id": "trn:rolling-stock:1234",
                    "railwayCompanyId": "trn:railway-company:fs",
                    "seriesCode": "E.646",
                    "locomotiveType": "ELECTRIC_LOCOMOTIVE",
                }
            ],
        )

        model = document["railwayModel"]
        self.assertEqual(model["id"], "trn:railway-model:example:ABC-1")
        self.assertEqual(model["manufacturerId"], "trn:manufacturer:example")
        self.assertEqual(len(model["rollingStocks"]), 1)

    def test_category_fields_are_limited_to_matching_schema_types(self) -> None:
        self.assertEqual(category_type_field("LOCOMOTIVES"), "locomotiveType")
        self.assertEqual(category_type_field("PASSENGER_CARS"), "passengerCarType")
        self.assertIsNone(category_type_field("TRAIN_SETS"))

        document = self._document()
        stock = document["railwayModel"]["rollingStocks"][0]
        stock["freightCarType"] = "TANK_CARS"
        issues = application_issues(document)
        self.assertIn(
            "is not applicable to category 'LOCOMOTIVES'",
            " ".join(str(issue) for issue in issues),
        )

    def test_application_checks_references_and_duplicate_identifiers(self) -> None:
        document = self._document()
        stock = document["railwayModel"]["rollingStocks"][0]
        stock["railwayCompanyId"] = "trn:railway-company:unknown"
        stock["id"] = document["railwayModel"]["id"]

        messages = [str(issue) for issue in application_issues(document)]
        self.assertTrue(any("unknown railway company ID" in issue for issue in messages))
        self.assertTrue(any("duplicate identifier" in issue for issue in messages))

    @staticmethod
    def _document() -> dict:
        return build_document(
            {"id": "trn:manufacturer:example", "name": "Example"},
            "example",
            [{"id": "trn:railway-company:fs", "name": "FS"}],
            {
                "productCode": "ABC-1",
                "description": {"it": "Modello"},
                "scale": "H0",
                "epoch": "IVb",
                "category": "LOCOMOTIVES",
                "powerMethod": "DC",
            },
            [
                {
                    "id": "trn:rolling-stock:1234",
                    "railwayCompanyId": "trn:railway-company:fs",
                    "seriesCode": "E.646",
                    "locomotiveType": "ELECTRIC_LOCOMOTIVE",
                }
            ],
        )


if __name__ == "__main__":
    unittest.main()
