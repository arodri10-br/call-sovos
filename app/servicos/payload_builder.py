"""Agrupamento de linhas Oracle e montagem de payloads DocFiscal."""

from __future__ import annotations

from datetime import date, datetime
from typing import Any

NF_KEYS = ("SLBNNF", "SLBSER", "SLDCT", "SLN001")


def _row_dict(columns: list[str], row: dict[str, Any] | tuple[Any, ...]) -> dict[str, Any]:
    if isinstance(row, dict):
        return {str(key): value for key, value in row.items()}
    return dict(zip(columns, row, strict=True))


def _lookup(row: dict[str, Any], column: str) -> Any:
    for key, value in row.items():
        if key.lower() == column.lower():
            return value
    return None


def _set_nested(target: dict[str, Any], path: str, value: Any) -> None:
    current = target
    parts = path.split(".")
    for part in parts[:-1]:
        current = current.setdefault(part, {})
    current[parts[-1]] = value


def _coerce(value: Any, value_type: str | None) -> Any:
    if value is None:
        return None
    if isinstance(value, datetime):
        return value.date().isoformat()
    if isinstance(value, date):
        return value.isoformat()
    if value_type == "number":
        return float(value)
    if value_type == "integer":
        return int(value)
    if value_type == "boolean" and not isinstance(value, bool):
        return str(value).strip().lower() in {"1", "true", "s", "sim", "y", "yes"}
    if value_type == "string" and not isinstance(value, str):
        return str(value)
    return value


def _key_for_row(row: dict[str, Any], key_columns_present: bool) -> str:
    if not key_columns_present:
        return "nota-unica"
    values = [_lookup(row, key) for key in NF_KEYS]
    return "/".join("" if value is None else str(value) for value in values)


def build_payloads(
    columns: list[str],
    rows: list[dict[str, Any] | tuple[Any, ...]],
    attributes: dict[str, dict[str, Any]],
    mappings: dict[str, str] | None = None,
    max_notas: int = 10,
) -> dict[str, Any]:
    """Monta payloads por nota, dados brutos e avisos a partir de linhas Oracle."""
    mappings = mappings or {}
    normalized_rows = [_row_dict(columns, row) for row in rows]
    lower_columns = {column.lower() for column in columns}
    key_columns_present = all(key.lower() in lower_columns for key in NF_KEYS)
    warnings: list[str] = []
    if not key_columns_present:
        warnings.append("Colunas de chave NF incompletas; todas as linhas foram tratadas como uma única nota.")
    groups: dict[str, list[dict[str, Any]]] = {}
    for row in normalized_rows:
        groups.setdefault(_key_for_row(row, key_columns_present), []).append(row)
    all_groups = list(groups.items())
    truncated = max(0, len(all_groups) - max_notas)
    if truncated:
        warnings.append(f"{truncated} nota(s) não foram processadas devido ao limite MAX_NOTAS={max_notas}.")
    selected_groups = all_groups[:max_notas]
    payloads = []
    raw_data = []
    for key, group in selected_groups:
        payload: dict[str, Any] = {}
        array_items: list[dict[str, Any]] = []
        raw_rows: list[dict[str, Any]] = []
        for index, row in enumerate(group, start=1):
            raw_rows.append({column: value for column, value in row.items() if not column.lower().startswith("docfiscal.")})
            item: dict[str, Any] = {}
            for column, value in row.items():
                if not column.lower().startswith("docfiscal.") or value is None:
                    continue
                alias = column.split(".", 1)[1]
                path = mappings.get(alias, alias)
                metadata = attributes.get(path)
                if not metadata:
                    continue
                converted = _coerce(value, metadata.get("tipo"))
                if metadata.get("em_array"):
                    if path.startswith("itensDocFiscal."):
                        _set_nested(item, path.removeprefix("itensDocFiscal."), converted)
                elif index == 1:
                    _set_nested(payload, path, converted)
            if item:
                item.setdefault("cdItemDocFiscal", index)
                array_items.append(item)
        if array_items:
            payload["itensDocFiscal"] = array_items
        payloads.append({"chave_nf": key if key_columns_present else None, "payload": payload})
        raw_data.append({"chave_nf": key if key_columns_present else None, "linhas": raw_rows})
    return {"payloads": payloads, "dados_brutos": raw_data, "avisos": warnings, "total_notas": len(all_groups), "truncadas": truncated}
