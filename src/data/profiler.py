from dataclasses import dataclass
from datetime import date, datetime
from decimal import Decimal, InvalidOperation
from enum import Enum
import re

import pandas as pd

from src.data.loader import LoadResult


class DataType(str, Enum):
    TEXT = "text"
    INTEGER = "integer"
    FLOAT = "float"
    DATE = "date"
    BOOLEAN = "boolean"
    UNKNOWN = "unknown"


class ColumnRole(str, Enum):
    DATE = "date"
    CATEGORY = "category"
    MEASURE = "measure"
    BOOLEAN = "boolean"
    IDENTIFIER = "identifier"
    FREE_TEXT = "free_text"
    UNKNOWN = "unknown"


@dataclass(frozen=True)
class ColumnProfile:
    column_id: str
    name: str
    data_type: DataType
    role: ColumnRole
    unit: str | None
    null_ratio: float
    is_constant: bool
    is_empty: bool
    is_ambiguous: bool
    allows_numeric_operations: bool
    is_filterable: bool

    @property
    def is_summary(self) -> bool:
        return self.is_constant


@dataclass
class TableProfile:
    data_version: str
    table_id: str
    raw_data: pd.DataFrame
    data: pd.DataFrame
    columns: list[ColumnProfile]


def _is_missing(value) -> bool:
    return bool(pd.isna(value)) or (
        isinstance(value, str)
        and not value.strip()
    )


def _get_non_null_values(
    series: pd.Series,
) -> pd.Series:

    return series[
        ~series.map(_is_missing).astype(bool)
    ]


def calculate_null_ratio(
    series: pd.Series,
) -> float:

    if len(series) == 0:
        return 1.0

    return sum(
        _is_missing(value)
        for value in series
    ) / len(series)


def is_empty_column(
    series: pd.Series,
) -> bool:

    return _get_non_null_values(series).empty


def is_constant_column(
    series: pd.Series,
) -> bool:

    return _get_non_null_values(series).nunique() == 1


_BOOLEAN_MAP = {
    "true": True,
    "false": False,
    "yes": True,
    "no": False,
    "evet": True,
    "hayır": False,
    "hayir": False,
}


def _parse_boolean(value):
    return _BOOLEAN_MAP.get(
        str(value).strip().casefold()
    )


def _is_boolean_value(value) -> bool:
    return _parse_boolean(value) is not None


def _has_leading_zero(value) -> bool:
    return (
        isinstance(value, str)
        and bool(
            re.fullmatch(r"0\d+", value.strip())
        )
    )


def _parse_date(value):
    if isinstance(value, datetime):
        return value

    if isinstance(value, date):
        return datetime.combine(
            value,
            datetime.min.time(),
        )

    if isinstance(value, str):
        text = value.strip()

        formats = (
            "%Y-%m-%d",
            "%d.%m.%Y",
            "%d/%m/%Y",
        )

        for date_format in formats:
            try:
                return datetime.strptime(
                    text,
                    date_format,
                )

            except ValueError:
                pass

        if re.match(
            r"^\d{4}-\d{2}-\d{2}[T ]\d{2}:\d{2}",
            text,
        ):
            try:
                parsed = datetime.fromisoformat(text)

                if parsed.tzinfo is None:
                    return parsed

            except ValueError:
                pass

    return None


def _is_date_value(value) -> bool:
    return _parse_date(value) is not None


def _parse_number(value) -> Decimal | None:
    if (
        _is_boolean_value(value)
        or _has_leading_zero(value)
    ):
        return None

    text = str(value).strip()

    if not re.fullmatch(
        r"[+-]?(?:\d+(?:\.\d*)?|\.\d+)"
        r"(?:[eE][+-]?\d+)?",
        text,
    ):
        return None

    try:
        number = Decimal(text)

        return (
            number
            if number.is_finite()
            else None
        )

    except InvalidOperation:
        return None


def detect_data_type(
    series: pd.Series,
) -> DataType:

    values = _get_non_null_values(series).tolist()

    if not values:
        return DataType.UNKNOWN

    if any(
        _has_leading_zero(value)
        for value in values
    ):
        return DataType.TEXT

    booleans = [
        _is_boolean_value(value)
        for value in values
    ]

    dates = [
        _is_date_value(value)
        for value in values
    ]

    numbers = [
        _parse_number(value)
        for value in values
    ]

    if all(booleans):
        return DataType.BOOLEAN

    if all(dates):
        return DataType.DATE

    if all(number is not None for number in numbers):

        if all(
            number == number.to_integral_value()
            for number in numbers
        ):
            return DataType.INTEGER

        return DataType.FLOAT

    if (
        any(booleans)
        or any(dates)
        or any(
            number is not None
            for number in numbers
        )
        or any(
            re.fullmatch(
                r"[+-]?\d+,\d+",
                str(value).strip(),
            )
            for value in values
        )
    ):
        return DataType.UNKNOWN

    return DataType.TEXT


def detect_column_role(
    name: str,
    series: pd.Series,
    data_type: DataType,
) -> ColumnRole:

    values = _get_non_null_values(series)

    if values.empty or data_type == DataType.UNKNOWN:
        return ColumnRole.UNKNOWN

    if data_type == DataType.DATE:
        return ColumnRole.DATE

    if data_type == DataType.BOOLEAN:
        return ColumnRole.BOOLEAN

    if data_type in (
        DataType.INTEGER,
        DataType.FLOAT,
    ):
        return ColumnRole.MEASURE

    if data_type == DataType.TEXT:

        if (
            any(
                _has_leading_zero(value)
                for value in values
            )
            or all(
                str(value).strip().isdigit()
                for value in values
            )
        ):
            return ColumnRole.IDENTIFIER

        if values.nunique() < len(values):
            return ColumnRole.CATEGORY

        return ColumnRole.FREE_TEXT

    return ColumnRole.UNKNOWN


def detect_unit(name: str) -> str | None:
    """
    Başlıkta açıkça ayrılmış birim bilgisini çıkarır.
    Örnek: Ağırlık (kg), Mesafe [m]
    """

    match = re.search(
        r"\[([^\[\]]+)\]\s*$|\(([^()]+)\)\s*$",
        name,
    )

    if not match:
        return None

    return next(
        group.strip()
        for group in match.groups()
        if group is not None
    )


def _convert_series(
    series: pd.Series,
    data_type: DataType,
) -> pd.Series:

    converted = []

    for value in series:

        if _is_missing(value):
            converted.append(None)
            continue

        if data_type == DataType.TEXT:
            converted.append(str(value))

        elif data_type == DataType.UNKNOWN:
            converted.append(value)

        elif data_type == DataType.BOOLEAN:
            parsed = _parse_boolean(value)

            if parsed is None:
                raise ValueError(
                    "Mantıksal türe çevrilemeyen "
                    f"değer: {value!r}"
                )

            converted.append(parsed)

        elif data_type == DataType.DATE:
            parsed = _parse_date(value)

            if parsed is None:
                raise ValueError(
                    f"Tarihe çevrilemeyen değer: {value!r}"
                )

            converted.append(parsed)

        else:
            parsed = _parse_number(value)

            if parsed is None or (
                data_type == DataType.INTEGER
                and parsed != parsed.to_integral_value()
            ):
                raise ValueError(
                    "Sayısal türe çevrilemeyen "
                    f"değer: {value!r}"
                )

            converted.append(
                int(parsed)
                if data_type == DataType.INTEGER
                else parsed
            )

    return pd.Series(
        converted,
        index=series.index,
        name=series.name,
        dtype=object,
    )


def _profile_and_convert(
    series,
    name,
    column_id,
    requested_type=None,
):
    data_type = (
        detect_data_type(series)
        if requested_type is None
        else DataType(requested_type)
    )

    typed = _convert_series(
        series,
        data_type,
    )

    empty = is_empty_column(series)
    constant = is_constant_column(typed)

    if empty:
        data_type = DataType.UNKNOWN

    role = detect_column_role(
        name,
        typed,
        data_type,
    )

    if (
        data_type == DataType.TEXT
        and any(
            _has_leading_zero(value)
            for value in _get_non_null_values(series)
        )
    ):
        role = ColumnRole.IDENTIFIER

    ambiguous = (
        data_type == DataType.UNKNOWN
        and not empty
    )

    profile = ColumnProfile(
        column_id=column_id,
        name=name,
        data_type=data_type,
        role=role,

        unit=(
            detect_unit(name)
            if role == ColumnRole.MEASURE
            else None
        ),

        null_ratio=calculate_null_ratio(series),

        is_constant=constant,
        is_empty=empty,
        is_ambiguous=ambiguous,

        allows_numeric_operations=(
            role == ColumnRole.MEASURE
            and not empty
            and not constant
            and not ambiguous
        ),

        is_filterable=(
            not empty
            and not constant
            and role != ColumnRole.UNKNOWN
        ),
    )

    return profile, typed


def profile_column(
    series: pd.Series,
    name: str,
    column_id: str | None = None,
) -> ColumnProfile:

    profile, _ = _profile_and_convert(
        series,
        name,
        column_id or name,
    )

    return profile


def profile_table(
    result: LoadResult,
) -> TableProfile:

    table = result.selected_table

    if table is None:
        raise ValueError(
            "Önce bir tablo seçilmelidir."
        )

    raw = table.data.copy(deep=True)
    typed = raw.copy(deep=True)

    columns = []

    for column_id in raw.columns:
        profile, series = _profile_and_convert(
            raw[column_id],
            column_id,
            column_id,
        )

        columns.append(profile)
        typed[column_id] = series

    return TableProfile(
        data_version=result.data_version,
        table_id=table.table_id,
        raw_data=raw,
        data=typed,
        columns=columns,
    )


def update_column(
    table: TableProfile,
    column_id: str,
    *,
    name: str | None = None,
    data_type: DataType | str | None = None,
) -> ColumnProfile:

    for index, old_profile in enumerate(
        table.columns
    ):
        if old_profile.column_id != column_id:
            continue

        new_name = (
            old_profile.name
            if name is None
            else name.strip()
        )

        if not new_name:
            raise ValueError(
                "Sütun adı boş olamaz."
            )

        requested_type = (
            old_profile.data_type
            if data_type is None
            else DataType(data_type)
        )

        profile, typed = _profile_and_convert(
            table.raw_data[column_id],
            new_name,
            column_id,
            requested_type,
        )

        table.data[column_id] = typed
        table.columns[index] = profile

        return profile

    raise ValueError(
        f"Sütun bulunamadı: {column_id}"
    )


def numeric_series(
    table: TableProfile,
    column_id: str,
) -> pd.Series:
    """
    Yalnızca sayısal işlem için uygun
    sütunların değerlerini döndürür.
    """

    profile = next(
        (
            profile
            for profile in table.columns
            if profile.column_id == column_id
        ),
        None,
    )

    if profile is None:
        raise ValueError(
            f"Sütun bulunamadı: {column_id}"
        )

    if not profile.allows_numeric_operations:
        raise ValueError(
            "Sütun sayısal işleme uygun değil: "
            f"{profile.name}"
        )

    return table.data[column_id].copy()