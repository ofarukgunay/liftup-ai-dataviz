from pathlib import Path
from unittest import TestCase

from src.data.loader import load_file

from src.data.profiler import (
    DataType,
    profile_table,
    update_column,
)

from src.data.filters import generate_filters


SAMPLE = (
    Path(__file__).resolve().parents[1]
    / "data"
    / "sample"
)


class FilterTests(TestCase):

    def test_sales_totals(self):
        result = load_file(
            SAMPLE / "satislar.csv"
        )

        data = profile_table(result).data

        # Genel kayıt ve adet kontrolü.
        self.assertEqual(len(data), 6)
        self.assertEqual(sum(data["adet"]), 89)

        self.assertEqual(
            data.groupby("urun")["adet"].sum().to_dict(),
            {
                "Kalem": 54,
                "Defter": 20,
                "Ajanda": 15,
            },
        )

        # Ocak ve Şubat kayıtları.
        january = data[
            data["tarih"].map(
                lambda value: value.month == 1
            )
        ]

        february = data[
            data["tarih"].map(
                lambda value: value.month == 2
            )
        ]

        self.assertEqual(len(january), 3)
        self.assertEqual(len(february), 3)

        self.assertEqual(
            january.groupby("urun")["adet"].sum().to_dict(),
            {
                "Kalem": 30,
                "Defter": 20,
            },
        )

        self.assertEqual(
            february.groupby("urun")["adet"].sum().to_dict(),
            {
                "Kalem": 24,
                "Ajanda": 15,
            },
        )

    def test_sales_filter_definitions(self):
        table = profile_table(
            load_file(SAMPLE / "satislar.csv")
        )

        filters = {
            item.column_id: item
            for item in generate_filters(table)
        }

        self.assertEqual(
            {
                key: item.kind
                for key, item in filters.items()
            },
            {
                "tarih": "date",
                "sehir": "multi_select",
                "urun": "multi_select",
                "adet": "range",
                "birim_fiyat": "range",
            },
        )

        self.assertEqual(
            set(filters["urun"].options),
            {"Kalem", "Defter", "Ajanda"},
        )

        self.assertEqual(
            filters["adet"].minimum,
            6,
        )

        self.assertEqual(
            filters["adet"].maximum,
            30,
        )

    def test_no_initial_filter(self):
        for filename in (
            "satislar.csv",
            "uretim.csv",
        ):
            table = profile_table(
                load_file(SAMPLE / filename)
            )

            before = table.data.copy(deep=True)

            filters = generate_filters(table)

            self.assertTrue(filters)

            self.assertTrue(
                all(
                    not item.active
                    and item.value is None
                    for item in filters
                )
            )

            self.assertEqual(
                [
                    item
                    for item in filters
                    if item.active
                ],
                [],
            )

            self.assertTrue(
                table.data.equals(before)
            )

    def test_production_schema(self):
        table = profile_table(
            load_file(SAMPLE / "uretim.csv")
        )

        self.assertEqual(
            {
                item.column_id
                for item in generate_filters(table)
            },
            {
                "hat",
                "vardiya",
                "tarih",
                "adet",
                "saat",
            },
        )

    def test_all_filter_kinds(self):
        content = (
            "a,b,c,d,e,f,g\n"
            "2025-01-01,X,10,Evet,001,Text A,\n"
            "2025-02-01,Y,20,Hayır,002,Text B,\n"
            "2025-03-01,X,,Evet,003,Text C,\n"
        ).encode()

        table = profile_table(
            load_file(content, "test.csv")
        )

        kinds = {
            (item.column_id, item.kind)
            for item in generate_filters(table)
        }

        self.assertEqual(
            kinds,
            {
                ("a", "date"),
                ("b", "multi_select"),
                ("c", "range"),
                ("c", "missing"),
                ("d", "boolean"),
                ("e", "search"),
                ("f", "search"),
                ("g", "missing"),
            },
        )

    def test_type_correction_recalculates_filter(self):
        table = profile_table(
            load_file(
                b"a\n10\n20\n",
                "test.csv",
            )
        )

        self.assertEqual(
            generate_filters(table)[0].kind,
            "range",
        )

        update_column(
            table,
            "a",
            data_type=DataType.TEXT,
        )

        updated_filter = generate_filters(table)[0]

        self.assertEqual(
            updated_filter.kind,
            "search",
        )

        self.assertFalse(updated_filter.active)

    def test_ambiguous_and_constant_no_numeric_range(self):
        table = profile_table(
            load_file(
                b"a,b\n10,7\nwrong,7\n",
                "test.csv",
            )
        )

        self.assertEqual(
            generate_filters(table),
            [],
        )