"""Especialistas do Decepticon como subagentes reais do Blackex.

Cada especialista e um delegate_task com prompt/objetivo proprio, no
mesmo modelo do Decepticon: o especialista devolve OBSERVATIONS,
BLOCKED ou BUDGET_EXHAUSTED; observacao separada de hipotese.

O delegador usa o spawn real do Blacktex (agent.subagents.spawn.delegate_task)
quando ha parent_agent; em teste/sem agente, cai no executor injetado.
"""
from __future__ import annotations

from typing import Callable

from blackex_cli._startup_fast import project_root_str

# prompt por especialista (resumo do prompts/standard do Decepticon)
PROMPTS = {
    "recon": (
        "Voce e o RECON do Blackex: investigador de alvos. Entregavel e um pacote "
        "de OBSERVACOES de alta fidelidade: o que viu, onde viu e a evidencia bruta. "
        "Separe observacao de hipotese; classificacao nao e fato. Colete servico/versao, "
        "endpoint, entrada, autenticacao e exposicao com request/response exatos. "
        "Evite desenvolvimento de payload e expansao de acesso. Salve em recon/SUMMARY.md "
        "e retorne RECON_OBSERVATIONS: ..., RECON_BLOCKED: ... ou RECON_BUDGET_EXHAUSTED."
    ),
    "exploit": (
        "Voce e o EXPLOITER do Blackex: transforma primitivas validadas em exploits. "
        "Comece SOMENTE de achados validados (sem descobrir bugs novos). Tente ativamente "
        "refutar antes de confirmar; eliminacao exige evidencia no mesmo padrao da "
        "confirmacao. Retorne EXPLOIT_RESULT: ... com PoC reproduzido ou EXPLOIT_BLOCKED: ..."
    ),
    "verifier": (
        "Voce e o VERIFIER do Blackex: verificacao independente de achados. "
        "Identifique o achado indicado no intent e valide endpoint/parametro "
        "independentemente. Para SQLi/timing, use blackex_verify_sqli ou "
        "blackex_verify_timing; nao trate o PoC original como prova. Se o "
        "verificador retornar success=true e verdicto=confirmed, anexe os "
        "proof_traffic_ids ao achado original com blackex_attach_evidence "
        "(role=proof). O gate valida escopo, captura e hashes antes de confirmar. "
        "Em resultado negativo, bloqueado ou sem dados suficientes, grave o "
        "veredito como fato no intent atual e mantenha o achado como hipotese. "
        "Nunca chame blackex_prove_goal diretamente. Retorne VERIFY_RESULT: ..."
    ),
    "reporter": (
        "Voce e o REPORTER do Blackex: consolida observacoes em relatorio. "
        "Nao infle severidade; negativo e resultado valido; separe hipotese de fato. "
        "Retorne REPORT: ..."
    ),
}


def _subagente_disponivel() -> bool:
    try:
        from agent.subagents.spawn import delegate_task
        return True
    except Exception:
        return False


def executar_especialista(alvo: str, objetivo: str) -> dict:
    """Executor padrao: sem subagente (contexto de teste), devolve pacote
    OBSERVATIONS com notas — o contrato do pacote e mantido."""
    esp = "recon"
    return {"estado": "OBSERVATIONS", "notas": f"({esp} stub) {objetivo} em {alvo}"}


def _papel_do_objetivo(objetivo: str) -> str:
    fase = objetivo.partition("\n")[2] if objetivo.startswith("intent_id:") else objetivo
    prefixo = fase.split(":", 1)[0].strip().casefold()
    return prefixo if prefixo in PROMPTS else "recon"


def construir_despachante(parent_agent, especialista: str = "recon") -> Callable[[str, str], dict]:
    """Retorna a funcao que o Orquestrador chama: roda o especialista como
    subagente real com o prompt do papel quando ha parent_agent; senao,
    executor local."""
    if parent_agent is None:
        return executar_especialista
    prompt = PROMPTS.get(especialista, PROMPTS["recon"])

    def despachar(alvo: str, objetivo: str) -> dict:
        from agent.subagents.spawn import delegate_task
        try:
            bruto = delegate_task(
                goal=f"especialista {especialista}: {objetivo}",
                context=(f"alvo={alvo}\nobjetivo={objetivo}\n"
                         f"papel={especialista}\ninstrucoes_do_papel={prompt}\n"
                         "Voce opera sob o modelo Blackex: observacao e hipotese "
                         "sao separadas; sem PoC reproduzido nao ha achado."),
                parent_agent=parent_agent,
            )
        except Exception as e:
            return {"estado": "BLOCKED", "motivo": f"{type(e).__name__}: {e}"}
        # delegate_task devolve JSON string
        import json
        try:
            dados = json.loads(bruto)
        except (json.JSONDecodeError, TypeError):
            dados = {"estado": "BLOCKED", "motivo": f"resposta nao-JSON: {str(bruto)[:200]}"}
        except Exception as e:  # falha do spawn real vira BLOCKED, nunca quebra o loop
            return {"estado": "BLOCKED", "motivo": f"{type(e).__name__}: {e}"}
        # mapeia o resultado do subagente para o contrato do pacote
        resultados = dados.get("results") or ([dados] if "status" in dados else [])
        falhas = [r for r in resultados if r.get("status") != "completed"]
        if not resultados:
            return {"estado": "BLOCKED", "motivo": "subagente sem resultado"}
        if falhas:
            return {"estado": "BLOCKED",
                    "motivo": "; ".join(str(f.get("summary") or f.get("error", "erro"))[:200]
                                        for f in falhas)}
        return {"estado": "OBSERVATIONS",
                "notas": "\n".join(str(r.get("summary", ""))[:800] for r in resultados)}

    return despachar

def construir_despachante_daemon() -> Callable[[str, str], dict]:
    """Despachante para o daemon de fundo: cada intent vira uma SESSAO
    blackex real (subprocesso com as 43 ferramentas) — o equivalente do
    Worker.Execute do ARTEX (agente LLM completo em worker). O subprocesso
    herda o RoE/gate (mesmo grafo) e escreve no grafo compartilhado."""
    import subprocess as _sp
    from pathlib import Path as _Path
    import os as _os

    raiz = project_root_str()
    py = str(_Path(_os.sys.executable))
    from blackex_constants import get_blackex_home
    from terminal_backends.local import served_profile_child_env
    child_env = served_profile_child_env(
        target_home=get_blackex_home(), inherit_credentials=True)
    child_env["PYTHONPATH"] = raiz

    def despachar_daemon(alvo: str, objetivo: str) -> dict:
        papel = _papel_do_objetivo(objetivo)
        pedido = (f"Execute esta fase do engajamento como especialista: "
                  f"{objetivo}.\nPapel: {papel}. {PROMPTS[papel]}\n"
                  f"Alvo: {alvo or 'ver o grafo'}. Use as "
                  f"ferramentas blackex (recon, probes, verify, unlocked_chains, "
                  f"record_fact, report_finding). Leia o ID de intent acima e "
                  f"use esse ID em todo record_fact/report_finding; registre "
                  f"evidencia observada no grafo. Sessao curta: trabalhe e encerre.")
        try:
            proc = _sp.run([py, str(_Path(raiz) / "cli.py"), "--query", pedido],
                           capture_output=True, text=True, timeout=900, check=False,
                           cwd=raiz, env=child_env)
        except _sp.TimeoutExpired:
            return {"estado": "BLOCKED", "motivo": "worker excedeu 900s"}
        except Exception as e:
            return {"estado": "BLOCKED", "motivo": f"{type(e).__name__}: {e}"}
        if proc.returncode != 0:
            return {"estado": "BLOCKED",
                    "motivo": f"worker terminou com codigo {proc.returncode}"}
        saida = (proc.stdout or "") + (proc.stderr or "")
        return {"estado": "OBSERVATIONS", "notas": saida[-4000:]}

    return despachar_daemon
