from datetime import datetime
from unittest import TestCase

import pandas as pd

from src.data.loader import load_file
from src.data.profiler import (
    ColumnRole,
    DataType,
    calculate_null_ratio,
    is_empty_column,
    is_constant_column,
    detect_data_type,
    profile_table,
    profile_column,
    update_column,
    numeric_series,
)


class ProfilerTests(TestCase):

    def test_missing_and_constant(self):
        cases = [
            ([10, 20, 30], 0, False, False),
            ([10, None, 10], 1/3, False, True),
            ([None, "", "  "], 1, True, False),
            ([0, 0, 0], 0, False, True),
            ([False, False], 0, False, True),
            (["NA", "NULL"], 0, False, False),
            ([], 1, True, False),
            ([pd.NA, float("nan")], 1, True, False),
        ]

        for values, ratio, empty, constant in cases:

            with self.subTest(values=values):
                series = pd.Series(
                    values,
                    dtype=object,
                )

                self.assertAlmostEqual(
                    calculate_null_ratio(series),
                    ratio,
                )

                self.assertEqual(
                    is_empty_column(series),
                    empty,
                )

                self.assertEqual(
                    is_constant_column(series),
                    constant,
                )

    def test_types(self):
        cases = [
            ([10, 20, 30], DataType.INTEGER),
            (["10", "20", "30"], DataType.INTEGER),
            ([12.5, 20.8, 30], DataType.FLOAT),
            (["-10", "20", "-30"], DataType.INTEGER),
            (
                ["2025-01-05", "2025-02-15"],
                DataType.DATE,
            ),
            (
                ["05.01.2025", "15.02.2025"],
                DataType.DATE,
            ),
            ([datetime(2025, 1, 5)], DataType.DATE),
            (["Evet", "Hayır"], DataType.BOOLEAN),
            (["Yes", "No"], DataType.BOOLEAN),
            ([True, False], DataType.BOOLEAN),
            (["Ankara", "İstanbul"], DataType.TEXT),
            (["00123", "00456"], DataType.TEXT),
            (["0", "1", "2"], DataType.INTEGER),
            ([10, None, "", 20], DataType.INTEGER),
            ([None, "", " "], DataType.UNKNOWN),
            (["10", "20", "Hatalı"], DataType.UNKNOWN),
            (
                ["2025-01-05", "Hatalı"],
                DataType.UNKNOWN,
            ),
            (
                ["Evet", "Belirsiz"],
                DataType.UNKNOWN,
            ),
            (
                [10, 20, 30, 40, 50, "X"],
                DataType.UNKNOWN,
            ),
        ]

        for values, expected in cases:

            with self.subTest(values=values):
                series = pd.Series(
                    values,
                    dtype=object,
                )

                self.assertEqual(
                    detect_data_type(series),
                    expected,
                )

    def test_roles_independent_of_column_names(self):
        cases = [
            (
                ["2025-01-01", "2025-02-01"],
                ColumnRole.DATE,
            ),
            (
                ["A", "B", "A"],
                ColumnRole.CATEGORY,
            ),
            (
                [10, 20, 30],
                ColumnRole.MEASURE,
            ),
            (
                ["Evet", "Hayır"],
                ColumnRole.BOOLEAN,
            ),
            (
                ["00123", "00456"],
                ColumnRole.IDENTIFIER,
            ),
            (
                ["Bir açıklama", "Başka açıklama"],
                ColumnRole.FREE_TEXT,
            ),
            (
                [10, "hatalı"],
                ColumnRole.UNKNOWN,
            ),
        ]

        for values, expected in cases:

            for name in ("A", "B", "X_Y"):

                with self.subTest(
                    values=values,
                    name=name,
                ):
                    profile = profile_column(
                        pd.Series(values, dtype=object),
                        name,
                    )

                    self.assertEqual(
                        profile.role,
                        expected,
                    )

    def test_profile_entire_table(self):
        result = load_file(
            b"field\n1\n2\n3\n4\n5\ntext\n",
            "test.csv",
        )

        profile = profile_table(result).columns[0]

        self.assertTrue(profile.is_ambiguous)

        self.assertFalse(
            profile.allows_numeric_operations
        )

        self.assertFalse(profile.is_filterable)

    def test_blank_and_summary(self):
        result = load_file(
            b"a,b\n,7\n,7\n",
            "test.csv",
        )

        first, second = profile_table(result).columns

        self.assertTrue(first.is_empty)

        self.assertNotEqual(
            first.role,
            ColumnRole.MEASURE,
        )

        self.assertFalse(
            first.allows_numeric_operations
        )

        self.assertTrue(second.is_summary)

        self.assertFalse(second.is_filterable)

        self.assertFalse(
            second.allows_numeric_operations
        )

    def test_explicit_unit(self):
        profile = profile_column(
            pd.Series([10, 20]),
            "X (kg)",
        )

        self.assertEqual(profile.unit, "kg")

        no_unit = profile_column(
            pd.Series([10, 20]),
            "X",
        )

        self.assertIsNone(no_unit.unit)

    def test_update_keeps_id_and_source(self):
        result = load_file(
            b"a\n12\n34\n",
            "test.csv",
        )

        table = profile_table(result)
        old_profile = table.columns[0]

        self.assertTrue(
            old_profile.allows_numeric_operations
        )

        new_profile = update_column(
            table,
            old_profile.column_id,
            name="Yeni",
            data_type=DataType.TEXT,
        )

        self.assertEqual(
            new_profile.column_id,
            old_profile.column_id,
        )

        self.assertEqual(
            new_profile.name,
            "Yeni",
        )

        self.assertEqual(
            new_profile.role,
            ColumnRole.IDENTIFIER,
        )

        self.assertFalse(
            new_profile.allows_numeric_operations
        )

        self.assertEqual(
            table.data["a"].tolist(),
            ["12", "34"],
        )

        self.assertEqual(
            table.raw_data["a"].tolist(),
            ["12", "34"],
        )

        restored = update_column(
            table,
            "a",
            data_type=DataType.INTEGER,
        )

        self.assertTrue(
            restored.allows_numeric_operations
        )

        self.assertEqual(
            table.data["a"].tolist(),
            [12, 34],
        )

    def test_ambiguous_column_correction(self):
        result = load_file(
            b"a\n10\ntext\n",
            "test.csv",
        )

        table = profile_table(result)

        self.assertTrue(
            table.columns[0].is_ambiguous
        )

        profile = update_column(
            table,
            "a",
            data_type=DataType.TEXT,
        )

        self.assertFalse(profile.is_ambiguous)
        self.assertTrue(profile.is_filterable)

        self.assertFalse(
            profile.allows_numeric_operations
        )

        self.assertEqual(
            table.data["a"].tolist(),
            ["10", "text"],
        )

    def test_invalid_type_change_does_not_mutate(self):
        contents = (
            b"a\n00123\n00456\n",
            b"a\n10\nwrong\n",
            b"a\n12.5\n13\n",
        )

        for content in contents:

            with self.subTest(content=content):
                table = profile_table(
                    load_file(content, "test.csv")
                )

                before = table.columns[0]
                data = table.data.copy()

                with self.assertRaises(ValueError):
                    update_column(
                        table,
                        "a",
                        name="Y",
                        data_type=DataType.INTEGER,
                    )

                self.assertEqual(
                    table.columns[0],
                    before,
                )

                pd.testing.assert_frame_equal(
                    table.data,
                    data,
                )

    def test_boolean_synonyms_are_constant(self):
        result = load_file(
            "a\nEvet\nYes\nTrue\n".encode(),
            "test.csv",
        )

        table = profile_table(result)

        self.assertTrue(
            table.columns[0].is_summary
        )

    def test_header_change_updates_unit(self):
        result = load_file(
            b"a\n1\n2\n",
            "test.csv",
        )

        table = profile_table(result)

        profile = update_column(
            table,
            "a",
            name="B [m]",
        )

        self.assertEqual(profile.unit, "m")

        self.assertEqual(
            profile.column_id,
            "a",
        )

        self.assertEqual(
            table.data["a"].tolist(),
            [1, 2],
        )

    def test_numeric_operations_guard(self):
        result = load_file(
            b"a,b,c,d\n"
            b"10,001,7,10\n"
            b"20,002,7,wrong\n",
            "test.csv",
        )

        table = profile_table(result)

        self.assertEqual(
            numeric_series(table, "a").tolist(),
            [10, 20],
        )

        for column in ("b", "c", "d"):

            with self.subTest(column=column):

                with self.assertRaises(ValueError):
                    numeric_series(
                        table,
                        column,
                    )