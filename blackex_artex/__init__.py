"""Blackex Artex — os dois grafos do ARTEX no Blacktex.

Asset graph: o que existe no alvo (assets, escopo, fingerprints).
Exploration graph: o que foi tentado, com que resultado e por que
(intents, fatos, achados), com anchors ligando os dois.
Toda conclusao do worker vira dado no grafo; dado nao instrui.
"""
from .grafo import GrafoAssets, GrafoExploracao, Intent, Fato, Achado

__all__ = ["Achado", "Fato", "GrafoAssets", "GrafoExploracao", "Intent"]


def _raiz_projeto() -> str:
    """A raiz do projeto, resolvida pelo helper canônico do CLI."""
    from blackex_cli._startup_fast import project_root_str
    return project_root_str()
