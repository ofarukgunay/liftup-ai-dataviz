from dataclasses import dataclass, field
from io import BytesIO, StringIO
from pathlib import Path
import csv
from uuid import uuid4

import pandas as pd
from openpyxl import load_workbook
from openpyxl.utils.cell import range_boundaries


@dataclass
class TableCandidate:
    table_id: str
    name: str
    data: pd.DataFrame
    sheet_name: str | None = None

    @property
    def preview(self) -> pd.DataFrame:
        return self.data.head(5).copy()

    @property
    def row_count(self) -> int:
        return len(self.data)

    @property
    def column_count(self) -> int:
        return len(self.data.columns)


@dataclass
class LoadResult:
    file_name: str
    data_version: str = field(
        default_factory=lambda: str(uuid4())
    )
    candidates: list[TableCandidate] = field(
        default_factory=list
    )
    selected_table_id: str | None = None

    @property
    def selected_table(self) -> TableCandidate | None:
        return next(
            (
                table
                for table in self.candidates
                if table.table_id == self.selected_table_id
            ),
            None,
        )

    @property
    def requires_selection(self) -> bool:
        return (
            len(self.candidates) > 1
            and self.selected_table_id is None
        )

    def select_table(self, table_id: str) -> TableCandidate:
        for table in self.candidates:
            if table.table_id == table_id:
                self.selected_table_id = table_id
                return table

        raise ValueError(f"Tablo bulunamadı: {table_id}")


def _read_source(source, file_name=None):
    if isinstance(source, (str, Path)):
        path = Path(source)
        return file_name or path.name, path.read_bytes()

    if isinstance(source, (bytes, bytearray)):
        if not file_name:
            raise ValueError("Dosya adı gerekli.")

        return file_name, bytes(source)

    if hasattr(source, "read"):
        name = file_name or getattr(source, "name", None)

        if not name:
            raise ValueError("Dosya adı gerekli.")

        if hasattr(source, "seek"):
            source.seek(0)

        content = source.read()

        if isinstance(content, str):
            content = content.encode("utf-8")

        if not isinstance(content, bytes):
            raise TypeError("Dosya içeriği okunamadı.")

        return name, content

    raise TypeError(
        "Dosya yolu, bytes veya dosya nesnesi gerekli."
    )


def _is_blank(value):
    return value is None or (
        isinstance(value, str)
        and not value.strip()
    )


def _rows_to_dataframe(rows):
    if not rows:
        raise ValueError("Tablo boş.")

    headers = []

    for index, value in enumerate(rows[0], start=1):
        base = (
            f"column_{index}"
            if _is_blank(value)
            else str(value)
        )

        name = base
        suffix = 2

        while name in headers:
            name = f"{base}_{suffix}"
            suffix += 1

        headers.append(name)

    return pd.DataFrame(
        rows[1:],
        columns=headers,
        dtype=object,
    )


def read_csv(
    source,
    file_name=None,
) -> TableCandidate:

    name, content = _read_source(source, file_name)

    try:
        text = content.decode("utf-8-sig")
    except UnicodeDecodeError:
        text = content.decode("cp1254")

    try:
        dialect = csv.Sniffer().sniff(
            text[:8192],
            delimiters=",;\t",
        )

        delimiter = dialect.delimiter

    except csv.Error:
        delimiter = ","

    rows = [
        row
        for row in csv.reader(
            StringIO(text),
            delimiter=delimiter,
            strict=True,
        )
        if row
    ]

    if not rows:
        raise ValueError("CSV boş.")

    width = len(rows[0])

    if any(len(row) != width for row in rows):
        raise ValueError(
            "CSV satırlarının sütun sayısı aynı değil."
        )

    return TableCandidate(
        table_id=str(uuid4()),
        name=Path(name).stem,
        data=_rows_to_dataframe(rows),
    )


def _detect_table_regions(rows):
    """
    Boş satır ve sütunlarla ayrılan
    bağımsız tablo adaylarını tespit eder.
    """

    if not rows:
        return []

    def groups(flags):
        result = []
        current = []

        for index, flag in enumerate(flags):
            if flag:
                current.append(index)

            elif current:
                result.append(current)
                current = []

        if current:
            result.append(current)

        return result

    def split(region):
        row_groups = groups([
            any(not _is_blank(value) for value in row)
            for row in region
        ])

        if not row_groups:
            return []

        if len(row_groups) > 1:
            return [
                table
                for group in row_groups
                for table in split([
                    region[index]
                    for index in group
                ])
            ]

        region = [
            region[index]
            for index in row_groups[0]
        ]

        column_groups = groups([
            any(
                not _is_blank(row[index])
                for row in region
            )
            for index in range(len(region[0]))
        ])

        if not column_groups:
            return []

        if len(column_groups) > 1:
            return [
                table
                for group in column_groups
                for table in split([
                    [row[index] for index in group]
                    for row in region
                ])
            ]

        return [[
            [
                row[index]
                for index in column_groups[0]
            ]
            for row in region
        ]]

    return split(rows)


def _cell_value(cell):
    value = cell.value
    number_format = cell.number_format

    if (
        type(value) in (int, float)
        and value >= 0
        and value == int(value)
        and len(number_format) > 1
        and set(number_format) == {"0"}
    ):
        return str(int(value)).zfill(
            len(number_format)
        )

    return value


def read_excel(
    source,
    file_name=None,
) -> list[TableCandidate]:

    _, content = _read_source(source, file_name)

    workbook = load_workbook(
        BytesIO(content),
        data_only=True,
    )

    candidates = []

    try:
        for sheet in workbook.worksheets:
            rows = [
                [
                    _cell_value(cell)
                    for cell in row
                ]
                for row in sheet.iter_rows()
            ]

            for table in sheet.tables.values():
                left, top, right, bottom = (
                    range_boundaries(table.ref)
                )

                data_end = bottom - (
                    table.totalsRowCount or 0
                )

                table_rows = [
                    row[left - 1:right]
                    for row in rows[top - 1:data_end]
                ]

                candidates.append(
                    TableCandidate(
                        table_id=str(uuid4()),
                        name=table.name,
                        data=_rows_to_dataframe(
                            table_rows
                        ),
                        sheet_name=sheet.title,
                    )
                )

                for row in rows[top - 1:bottom]:
                    row[left - 1:right] = (
                        [None] * (right - left + 1)
                    )

            regions = _detect_table_regions(rows)

            for index, region in enumerate(
                regions,
                start=1,
            ):
                name = (
                    sheet.title
                    if len(regions) == 1
                    and not sheet.tables
                    else f"{sheet.title}_{index}"
                )

                candidates.append(
                    TableCandidate(
                        table_id=str(uuid4()),
                        name=name,
                        data=_rows_to_dataframe(region),
                        sheet_name=sheet.title,
                    )
                )

    finally:
        workbook.close()

    return candidates


def load_file(
    source,
    file_name=None,
) -> LoadResult:

    name, content = _read_source(source, file_name)
    extension = Path(name).suffix.lower()

    if extension == ".csv":
        candidates = [
            read_csv(content, name)
        ]

    elif extension == ".xlsx":
        candidates = read_excel(content, name)

    else:
        raise ValueError(
            f"Desteklenmeyen dosya biçimi: {extension}"
        )

    if not candidates:
        raise ValueError(
            "Dosyada tablo bulunamadı."
        )

    result = LoadResult(
        file_name=Path(name).name,
        candidates=candidates,
    )

    if len(candidates) == 1:
        result.select_table(
            candidates[0].table_id
        )

    return result