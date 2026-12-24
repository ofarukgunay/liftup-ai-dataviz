from dataclasses import dataclass

from src.data.profiler import (
    ColumnRole,
    TableProfile,
    _get_non_null_values,
)


@dataclass(frozen=True)
class FilterDefinition:
    column_id: str
    name: str
    kind: str
    options: tuple = ()
    minimum: object = None
    maximum: object = None
    unit: str | None = None
    active: bool = False
    value: object = None


def generate_filters(
    table: TableProfile,
) -> list[FilterDefinition]:

    filters = []

    for profile in table.columns:

        column_id = profile.column_id

        values = _get_non_null_values(
            table.data[column_id]
        )

        common = {
            "column_id": column_id,
            "name": profile.name,
        }

        if profile.is_filterable:

            # Tarih ve sayısal aralık filtreleri.
            if profile.role in (
                ColumnRole.DATE,
                ColumnRole.MEASURE,
            ):
                filters.append(
                    FilterDefinition(
                        **common,

                        kind=(
                            "date"
                            if profile.role == ColumnRole.DATE
                            else "range"
                        ),

                        minimum=values.min(),
                        maximum=values.max(),
                        unit=profile.unit,
                    )
                )

            # Kategori filtresi.
            elif profile.role == ColumnRole.CATEGORY:
                filters.append(
                    FilterDefinition(
                        **common,
                        kind="multi_select",

                        options=tuple(
                            values.drop_duplicates()
                        ),
                    )
                )

            # Mantıksal filtre.
            elif profile.role == ColumnRole.BOOLEAN:
                filters.append(
                    FilterDefinition(
                        **common,
                        kind="boolean",
                        options=(True, False),
                    )
                )

            # Kod, kimlik ve serbest metin filtresi.
            elif profile.role in (
                ColumnRole.IDENTIFIER,
                ColumnRole.FREE_TEXT,
            ):
                filters.append(
                    FilterDefinition(
                        **common,
                        kind="search",
                    )
                )

        # Boş değer filtresi.
        if profile.null_ratio > 0:
            filters.append(
                FilterDefinition(
                    **common,
                    kind="missing",
                    options=(
                        "only_missing",
                        "exclude_missing",
                    ),
                )
            )

    return filters