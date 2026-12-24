from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from uuid import UUID

from openpyxl import Workbook
from openpyxl.worksheet.table import Table

from src.data.loader import load_file


def workbook_bytes(workbook):
    with BytesIO() as stream:
        workbook.save(stream)
        workbook.close()
        return stream.getvalue()


class LoaderTests(TestCase):

    def test_csv_loading(self):
        result = load_file(
            b"urun,adet\nKalem,30\nDefter,20\n",
            "satislar.csv",
        )

        self.assertEqual(
            result.file_name,
            "satislar.csv",
        )

        self.assertFalse(result.requires_selection)
        self.assertEqual(len(result.candidates), 1)
        self.assertEqual(
            result.selected_table.row_count, 2
        )
        self.assertEqual(
            result.selected_table.column_count, 2
        )
        self.assertEqual(
            result.selected_table.data["urun"].tolist(),
            ["Kalem", "Defter"],
        )

    def test_csv_preserves_leading_zeros(self):
        result = load_file(
            b"kod,adet\n00123,10\n00456,20\n",
            "kodlar.csv",
        )

        self.assertEqual(
            result.selected_table.data["kod"].tolist(),
            ["00123", "00456"],
        )

    def test_csv_upload_object(self):
        source = BytesIO(
            "Şehir;Kod\nİzmir;00123\n".encode(
                "utf-8-sig"
            )
        )

        result = load_file(source, "test.csv")

        self.assertEqual(
            result.selected_table.data.iloc[0].tolist(),
            ["İzmir", "00123"],
        )

    def test_table_preview(self):
        result = load_file(
            b"adet\n1\n2\n3\n4\n5\n6\n",
            "veriler.csv",
        )

        self.assertEqual(
            result.selected_table.row_count, 6
        )

        self.assertEqual(
            len(result.selected_table.preview), 5
        )

    def test_single_excel_table(self):
        workbook = Workbook()
        sheet = workbook.active
        sheet.title = "Satis"

        sheet.append(["Urun", "Adet"])
        sheet.append(["Kalem", 30])

        result = load_file(
            workbook_bytes(workbook),
            "test.xlsx",
        )

        self.assertEqual(len(result.candidates), 1)
        self.assertFalse(result.requires_selection)

        self.assertEqual(
            result.selected_table.sheet_name,
            "Satis",
        )

        self.assertEqual(
            result.selected_table.row_count, 1
        )

    def test_multiple_excel_sheets(self):
        workbook = Workbook()

        sales = workbook.active
        sales.title = "Satis"
        sales.append(["Urun", "Adet"])
        sales.append(["Kalem", 30])

        production = workbook.create_sheet("Uretim")
        production.append(["Hat", "Adet"])
        production.append(["Hat A", 100])

        workbook.create_sheet("Bos")

        result = load_file(
            workbook_bytes(workbook),
            "test.xlsx",
        )

        self.assertEqual(len(result.candidates), 2)
        self.assertTrue(result.requires_selection)
        self.assertIsNone(result.selected_table)

        selected = result.select_table(
            result.candidates[1].table_id
        )

        self.assertIs(result.selected_table, selected)
        self.assertEqual(selected.name, "Uretim")
        self.assertFalse(result.requires_selection)

    def test_multiple_tables_in_same_sheet(self):
        workbook = Workbook()
        sheet = workbook.active

        sheet.append([
            "Urun", "Adet", None, "Hat", "Adet"
        ])

        sheet.append([
            "Kalem", 30, None, "Hat A", 100
        ])

        sheet.append([
            "Defter", 20, None, "Hat B", 200
        ])

        sheet.append([None] * 5)

        sheet.append(["Sehir", "Satis"])
        sheet.append(["Ankara", 50])
        sheet.append(["Izmir", 40])

        result = load_file(
            workbook_bytes(workbook),
            "test.xlsx",
        )

        self.assertEqual(len(result.candidates), 3)
        self.assertTrue(result.requires_selection)

        for table in result.candidates:
            self.assertEqual(
                (table.row_count, table.column_count),
                (2, 2),
            )

    def test_mixed_excel_tables(self):
        workbook = Workbook()
        sheet = workbook.active

        sheet.append([
            "Urun", "Adet", None,
            "Hat", "Adet", "Not"
        ])

        sheet.append([
            "Kalem", 30, None,
            "Hat A", 100, None
        ])

        sheet.append([
            "Defter", 20, None,
            "Hat B", 200, None
        ])

        sheet.add_table(
            Table(
                displayName="SatisTablosu",
                ref="A1:B3",
            )
        )

        result = load_file(
            workbook_bytes(workbook),
            "test.xlsx",
        )

        self.assertEqual(len(result.candidates), 2)

        self.assertEqual(
            result.candidates[0].name,
            "SatisTablosu",
        )

        self.assertEqual(
            result.candidates[1].column_count,
            3,
        )

        self.assertTrue(
            result.candidates[1]
            .data["Not"].isna().all()
        )

    def test_excel_preserves_leading_zeros(self):
        workbook = Workbook()
        sheet = workbook.active

        sheet.append(["Alan A"])
        sheet.append(["00123"])
        sheet.append([456])

        sheet["A3"].number_format = "00000"

        result = load_file(
            workbook_bytes(workbook),
            "test.xlsx",
        )

        self.assertEqual(
            result.selected_table.data["Alan A"].tolist(),
            ["00123", "00456"],
        )

    def test_unique_data_version(self):
        with TemporaryDirectory() as temp_dir:
            path = Path(temp_dir) / "test.csv"

            path.write_text(
                "urun,adet\nKalem,30\n",
                encoding="utf-8",
            )

            first = load_file(path)

            path.write_text(
                "urun,adet\nKalem,50\n",
                encoding="utf-8",
            )

            second = load_file(path)
            third = load_file(path)

        self.assertEqual(
            first.file_name,
            second.file_name,
        )

        self.assertEqual(
            len({
                first.data_version,
                second.data_version,
                third.data_version,
            }),
            3,
        )

        self.assertEqual(
            UUID(first.data_version).version,
            4,
        )

        self.assertEqual(
            first.selected_table.data["adet"].tolist(),
            ["30"],
        )

        self.assertEqual(
            second.selected_table.data["adet"].tolist(),
            ["50"],
        )

    def test_unsupported_file_format(self):
        with self.assertRaises(ValueError):
            load_file(b"test", "test.txt")

    def test_missing_file(self):
        with TemporaryDirectory() as temp_dir:
            with self.assertRaises(FileNotFoundError):
                load_file(
                    Path(temp_dir) / "missing.csv"
                )

    def test_empty_excel(self):
        with self.assertRaises(ValueError):
            load_file(
                workbook_bytes(Workbook()),
                "bos.xlsx",
            )

    def test_invalid_table_selection(self):
        result = load_file(
            b"x\n1\n",
            "test.csv",
        )

        with self.assertRaises(ValueError):
            result.select_table("gecersiz-id")

    def test_empty_or_malformed_csv(self):
        for content in (
            b"",
            b"a,b\n1,2,3\n",
        ):
            with self.subTest(content=content):
                with self.assertRaises(ValueError):
                    load_file(content, "test.csv")

    def test_duplicate_headers(self):
        result = load_file(
            b"a,a,a_2\n1,2,3\n",
            "test.csv",
        )

        self.assertEqual(
            len(set(
                result.selected_table.data.columns
            )),
            3,
        )

        self.assertEqual(
            result.selected_table.data.iloc[0].tolist(),
            ["1", "2", "3"],
        )