"""Validação de aliases SQL contra o dicionário e o De/Para."""

from __future__ import annotations

from difflib import SequenceMatcher
from typing import Any

from app.db import get_connection
from app.servicos.alias_parser import parse_query


def _suggestions(alias: str, paths: list[str]) -> list[str]:
    """Ordena até cinco sugestões comparando caminho completo e último segmento."""
    alias_last = alias.rsplit(".", 1)[-1].lower()
    ranked = []
    for path in paths:
        path_last = path.rsplit(".", 1)[-1].lower()
        score = max(SequenceMatcher(None, alias.lower(), path.lower()).ratio(), SequenceMatcher(None, alias_last, path_last).ratio())
        if score >= 0.6:
            ranked.append((score, path))
    return [path for _, path in sorted(ranked, key=lambda value: (-value[0], value[1]))[:5]]


def validate_query(query: str) -> dict[str, Any]:
    """Resolve cada alias pela ordem exato, De/Para e sugestões."""
    parsed = parse_query(query)
    aliases = parsed["aliases"]
    with get_connection() as connection:
        active_paths = [row[0] for row in connection.execute("SELECT caminho FROM api_atributos WHERE ativo = 1 ORDER BY caminho")]
        results = []
        for alias_item in aliases:
            alias = alias_item["alias_sql"]
            exact = connection.execute("SELECT caminho FROM api_atributos WHERE caminho = ? AND ativo = 1", (alias,)).fetchone()
            if exact:
                results.append({**alias_item, "estado": "ok", "caminho_resolvido": exact[0], "sugestoes": []})
                continue
            mapped = connection.execute("SELECT caminho_api FROM de_para WHERE alias_sql = ? AND ativo = 1", (alias,)).fetchone()
            if mapped:
                results.append({**alias_item, "estado": "mapeado", "caminho_resolvido": mapped[0], "sugestoes": []})
                continue
            results.append({**alias_item, "estado": "desconhecido", "caminho_resolvido": None, "sugestoes": _suggestions(alias, active_paths)})
    counts = {state: sum(item["estado"] == state for item in results) for state in ("ok", "mapeado", "desconhecido")}
    return {"aliases": results, "chaves_nf": parsed["chaves_nf"], "contadores": counts, "pode_executar": counts["desconhecido"] == 0}
