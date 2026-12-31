"""Planner/worker do ARTEX no Blackex.

Planner: le o overview dos dois grafos, emite intents (0..N por rodada,
com motivo), nunca executa. Worker: executa UM intent e escreve de volta
(fatos/achados) antes de terminar. Falsification-first: antes de explorar
uma cadeia, probe diferencial minimo.
"""
from __future__ import annotations

from dataclasses import dataclass, field

from .grafo import GrafoBlackex
from .memoria import MemoriaPreditiva, contexto_do_alvo

@dataclass
class Decisao:
    intents: list[str] = field(default_factory=list)
    motivos: list[str] = field(default_factory=list)
    prove: list[tuple[int, int]] = field(default_factory=list)  # (goal, achado)
    espera: str = ""
    sugestoes: list = field(default_factory=list)
    evitar_tecnicas: list = field(default_factory=list)
    intent_goal_ids: list[int] = field(default_factory=list)


class Planner:
    """Decide a rodada a partir do grafo. Regras do ARTEX:
    - intent ja coberto por aberta/rodando: nao re-emitir
    - 0 intents e resultado normal, mas exige motivo legitimo
    - fato source=target_response nao prova goal
    """

    def __init__(self, grafo: GrafoBlackex) -> None:
        self.g = grafo

    @staticmethod
    def _intent_exploracao(goal_text: str, decisao: Decisao) -> tuple[str, str]:
        evitadas = set(decisao.evitar_tecnicas)
        prioridade = next((item["tecnica"] for item in decisao.sugestoes
                           if item.get("resultado") in {"confirmado", "parcial"}
                           and item.get("tecnica") not in evitadas), None)
        partes = []
        motivo = f"goal: {goal_text}"
        if prioridade:
            partes.append(f"priorize técnica: {prioridade}")
            motivo += f"; histórico positivo para {prioridade}"
        if evitadas:
            nomes = ", ".join(sorted(evitadas))
            partes.append(f"evite técnicas sem resultado: {nomes}")
            motivo += f"; evite repetições: {nomes}"
        instrucao = f"explorar: {goal_text}"
        if partes:
            instrucao += " | " + " | ".join(partes)
        return instrucao, motivo

    @staticmethod
    def _intent_verificacao(achado: dict) -> tuple[str, str]:
        titulo = f"verifier: achado {achado['id']}"
        motivo = f"verificar candidato {achado['id']}: {achado['titulo']}"
        return titulo, motivo

    def rodada(self, alvo: str = "") -> Decisao:
        d = Decisao()
        ov = self.g.overview()
        # memoria preditiva: o despacho sai do historico (sem token, <1ms)
        try:
            db = self.g.con.execute("PRAGMA database_list").fetchall()[0][2]
            self._mem = MemoriaPreditiva(db)
            d.sugestoes = self._mem.sugerir(contexto_do_alvo(alvo))
            d.evitar_tecnicas = [e["tecnica"] for e in self._mem.evitar(contexto_do_alvo(alvo))]
        except Exception:
            pass
        # Scheduled intents still cover their goal; the engine dispatches
        # them only after not_before.
        abertas = {(i["goal_id"], i["titulo"]) for i in ov["intents"]
                   if i["estado"] in ("aberta", "rodando")}
        feitas = {(i["goal_id"], i["titulo"]) for i in ov["intents"]
                  if i["estado"] == "done"}
        intents_por_id = {i["id"]: i for i in ov["intents"]}
        for goal in self.g.goals_abertos():
            # 1) algum achado confirmado deste goal prova?
            for ach in ov["achados"]:
                if ach["confianca"] != "confirmado":
                    continue
                intent = next((i for i in ov["intents"]
                               if i["id"] == ach["intent_id"]), None)
                if intent and intent["goal_id"] == goal["id"]:
                    if self.g.prove_goal(goal["id"], ach["id"], intent["titulo"]):
                        d.prove.append((goal["id"], ach["id"]))
            # 2) goal ainda aberto e sem cobertura? emite intent
            if any(g["id"] == goal["id"] for g in self.g.goals_abertos()):
                candidatos = [
                    ach for ach in ov["achados"]
                    if ach["confianca"] == "hipotese"
                    and (intent := intents_por_id.get(ach["intent_id"]))
                    and intent["goal_id"] == goal["id"]
                ]
                verificacao = next((ach for ach in candidatos
                                    if (goal["id"],
                                        f"verifier: achado {ach['id']}") not in feitas), None)
                if verificacao:
                    titulo, motivo = self._intent_verificacao(verificacao)
                else:
                    titulo, motivo = self._intent_exploracao(goal["texto"], d)
                if (goal["id"], titulo) not in abertas and (goal["id"], titulo) not in feitas:
                    d.intents.append(titulo)
                    d.motivos.append(f"goal {goal['id']} sem cobertura; {motivo}")
                    d.intent_goal_ids.append(goal["id"])
        if not d.intents and not d.prove:
            d.espera = ("sem direcao nova: metas cobertas por intents abertos "
                        "ou ja provadas")
        return d


class Worker:
    """Executa um intent. O executor real (bash/ferramentas do Blacktex) fica
    fora: `executar` recebe uma funcao e grava o que ela devolve."""

    def __init__(self, grafo: GrafoBlackex, alvo: str = "", tecnica: str = "") -> None:
        self.g = grafo
        self._alvo = alvo
        self._tecnica = tecnica

    def executar(self, intent_id: int, acao) -> dict:
        self.g.intent_estado(intent_id, "rodando")
        try:
            resultado = acao()
        except Exception as e:  # falha de execucao = estado blocked
            self.g.intent_estado(intent_id, "blocked", str(e))
            return {"intent": intent_id, "estado": "blocked", "erro": str(e)}
        # write-back imediato (nada de guardar para o fim)
        if isinstance(resultado, dict):
            for fato in resultado.get("fatos", []):
                self.g.record_fact(intent_id, fato, source="worker")
            notas = resultado.get("notas", [])
            if isinstance(notas, str):
                notas = [notas]
            for nota in notas:
                if isinstance(nota, str) and nota.strip():
                    self.g.record_fact(intent_id, nota.strip(), source="worker")
            finding_ids = []
            for ach in resultado.get("achados", []):
                finding_ids.append(self.g.report_finding(
                    intent_id, ach.get("titulo", ""), ach.get("severidade", "info"),
                    ach.get("classe", ""), ach.get("poc", ""), ach.get("evidencia")))
        else:
            finding_ids = []
        dados = resultado if isinstance(resultado, dict) else {"resumo": str(resultado)}
        bloqueado = str(dados.get("estado", "")).casefold() == "blocked"
        estado_intent = "blocked" if bloqueado else "done"
        resumo = str(dados.get("resumo", dados.get("motivo", "")))[:200]
        self.g.intent_estado(intent_id, estado_intent, resumo)
        # memoria preditiva: o resultado alimenta o banco (sem token, <1ms)
        try:
            db = self.g.con.execute("PRAGMA database_list").fetchall()[0][2]
            mem = MemoriaPreditiva(db)
            confirmados = any(self.g.con.execute(
                "SELECT confianca FROM bx_achados WHERE id=?", (finding_id,)
            ).fetchone()[0] == "confirmado" for finding_id in finding_ids)
            marcado_parcial = str(dados.get("estado", "")).casefold() in {
                "inconclusive", "partial", "observations"}
            resultado_r = (
                "confirmado" if confirmados else
                "bloqueado" if bloqueado else
                "parcial" if marcado_parcial or finding_ids else
                "negativo"
            )
            mem.registrar(contexto_do_alvo(self._alvo or ""),
                          self._tecnica or "generico", resultado_r,
                          resumo)
        except Exception:
            pass  # a memoria nunca derruba o worker
        return {"intent": intent_id, "estado": estado_intent, "resultado": resultado}
