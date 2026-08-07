"""Extração dos aliases DocFiscal e das chaves de nota da query SQL."""

from __future__ import annotations

import re
from dataclasses import asdict, dataclass

ALIAS_PATTERN = re.compile(r'"(docfiscal\.[^"]+)"', re.IGNORECASE)
NF_KEY_PATTERN = re.compile(r"\b(SLBNNF|SLBSER|SLDCT|SLN001)\b", re.IGNORECASE)
NF_KEYS = ("SLBNNF", "SLBSER", "SLDCT", "SLN001")


@dataclass(frozen=True)
class SqlAlias:
    """Alias DocFiscal e a linha da primeira ocorrência."""

    alias_sql: str
    linha: int


def parse_query(query: str) -> dict[str, object]:
    """Extrai aliases únicos e chaves NF encontradas no texto SQL."""
    aliases: list[SqlAlias] = []
    seen: set[str] = set()
    for match in ALIAS_PATTERN.finditer(query):
        alias = match.group(1)
        normalized = alias[len("docfiscal.") :]
        if normalized.lower() in seen:
            continue
        seen.add(normalized.lower())
        aliases.append(SqlAlias(alias_sql=normalized, linha=query.count("\n", 0, match.start()) + 1))
    keys: list[str] = []
    for match in NF_KEY_PATTERN.finditer(query):
        key = match.group(1).upper()
        if key not in keys:
            keys.append(key)
    return {"aliases": [asdict(alias) for alias in aliases], "chaves_nf": keys}
