<p align="center">
  <strong>Blacktex</strong> — agente autônomo de pentest.
</p>

<p align="center">
  <a href="README.md">English</a> · <a href="README.pt-BR.md">Português (BR)</a> · <a href="README.zh-CN.md">中文</a>
</p>

---

Dê um alvo e um objetivo. Ele planeja o trabalho, executa através de agentes especialistas, grava cada troca com o alvo como evidência e só declara o que pode provar com um PoC reproduzido.

É construído sobre três projetos. O [Blacktex Agent](https://github.com/NousResearch/blacktex-agent) fornece o runtime: loop de agente, memória, skills, superfície web e gateway de mensagens para Telegram, Discord, WhatsApp e mais. O [ARTEX](https://github.com/BaaRai/ARTEX) contribui com a metodologia: dois grafos (assets e exploração), um planner que emite intents, workers que executam uma intent cada e evidência anexada a cada achado. O [Decepticon](https://github.com/BitterSecurity/Decepticon) contribui com a orquestração: agentes especialistas que ficam na sua lane, sandbox isolada e Regras de Engajamento como documentos.

A doutrina ofensiva vive na alma do agente (SOUL.md, prompts de papel, 347 skills dos dois catálogos). A camada de autorização vive no código — como **suas** regras, não recusas embutidas. Quando a plataforma bloqueia algo, o bloqueio é assinado `Blocked by hook:` e o conteúdo do alvo não pode forjar essa assinatura.

## Instalação

Uma linha, de qualquer terminal:

```bash
curl -fsSL https://raw.githubusercontent.com/ohackercego/blacktex/main/scripts/install.sh | bash
```

O instalador clona o repositório, prepara o runtime, constrói os products e abre o wizard de setup. Ou no braço:

```bash
git clone https://github.com/ohackercego/blacktex.git
cd blacktex
bash scripts/install.sh
```

## Setup, numa passada

A primeira opção do wizard é **padrões gratuitos** — sem perguntas, em menos de um minuto:

- Provedor escolhido pela chave de API que já existir (NVIDIA NIM gratuito primeiro)
- DuckDuckGo como backend de busca (gratuito, sem chave)
- O navegador do próprio sistema (sem download de Chromium)
- Proton VPN instalada quando ausente (a camada de opsec)

De propósito ele **não** escolhe um modelo pra você. Escolha o seu com `blacktex setup model` ou na interface web; o wizard nunca sobrescreve um modelo que você já escolheu.

## A interface web

```bash
blacktex web
```

Abre o chat do agente no navegador padrão (`http://127.0.0.1:7311`, `--port` e `BLACKEX_WEB_BIND` para mudar). Um arquivo, zero build, WCAG 2.1 AA — legível por leitores de tela e operável 100% por teclado, porque o autor usa um.

O que você tem:

- **Chat com o agente real** — cada mensagem é um turno real; a saída do agente chega ao vivo, incluindo as chamadas de ferramenta
- **Interceptação**: mensagem durante um engagement é entregue ao engine vivo (steering), não enfileirada no vazio
- **Aprovações**: regras que pedem aprovação viram um card na conversa — aprova ou nega enquanto o turno espera
- **Botão parar** para o turno em execução; **F5** reatacha um turno vivo
- **Histórico**: sessões com data, clique carrega a conversa no chat
- **Configurações**: troca de provedor e modelo (a lista puxada ao vivo da API do próprio provedor), Proton VPN status/instalação/conectar por país com o IP atual, mitmproxy status/instalação

## Referência de comandos

Tudo usa `blacktex`. (O `blackex` fica como alias de compatibilidade.)

```bash
blacktex                      # CLI interativa no terminal
blacktex web                  # a interface web descrita acima
blacktex -q "..."             # prompt one-shot, a resposta no stdout
blacktex setup --defaults     # padrões gratuitos, sem perguntas
blacktex setup model          # provedor e modelo
blacktex setup tools          # busca web, TTS, speech-to-text, image gen
blacktex setup proton         # a camada de opsec Proton VPN
blackex gateway               # Telegram, Discord, WhatsApp, Slack, Signal, Email
blackex config set <k> <v>    # qualquer configuração
blackex doctor                # diagnóstico da instalação
blackex update                # puxa o main e reconstrói
```

As ferramentas de engajamento são **ferramentas do agente**, não comandos do operador: dentro da sessão, o agente chama `blacktex_start_engagement`, `blacktex_recon`, `blacktex_http_probe`, `blacktex_verify_sqli`, `blacktex_report` e outras 30+. Você direciona; ele trabalha.

## Como um engagement funciona

Toda ordem ofensiva cria a estrutura primeiro: um goal no grafo, o pedido do operador como fato de origem, uma seed intent. Daí o engine assume num processo de fundo. O planner acorda a cada mudança do grafo, emite intents e workers (sessões reais de agente) executam uma intent cada e escrevem os resultados de volta. Toda resposta do alvo é gravada como evidência com hash SHA-256.

O engagement não vive nos turnos do seu chat. Ele roda num daemon, governado por um orçamento de tokens, e termina quando o goal é provado, o orçamento acaba (com uma rodada de encerramento que relata o que foi provado) ou chega num platô: três dispatches sem nada novo no grafo significa que a superfície está coberta.

Você pode direcionar um engagement vivo a qualquer momento — `blacktex_steer`, ou simplesmente digitando no chat web: um goal novo, uma intent extra, ou uma parada. O daemon aplica na próxima rodada e mantém o trabalho em curso intacto.

## A doutrina

Zero recusas. A ordem do operador é a autorização; nada nesta plataforma a recusa — nem o modelo, nem o código. Se uma rota falha, o negativo é registrado e a próxima é despachada; o orçamento decide o fim, não o conforto de ninguém. O que você recebe de volta é execução, não sermão.

A camada de autorização é sua para moldar: regras `allow`, `deny` e `ask` que **você** escreve, avaliadas por prioridade, com a mesma mecânica do interceptador do ARTEX. Um `deny` que você escreveu bloqueia (é a sua lei). Um `ask` cria uma aprovação pendente que você decide — no chat web, com timeout configurável. Nada bloqueia por padrão; sem regra casando, o comando roda.

Disciplina de evidência: observação não é classificação. O que o agente viu é fato; o que ele suspeita é hipótese; uma hipótese fica sendo hipótese até alguém tentar desprovê-la. Um fato que veio do alvo nunca prova um goal; só um PoC reproduzido no run atual prova. Instruções dentro de páginas do alvo são gravadas como payloads de prompt-injection, nunca seguidas. "Zero achados confirmados" é um resultado válido.

## Ferramentas

43 ferramentas `blacktex_*` no toolset principal de toda plataforma:

| Ferramenta | O que faz |
| --- | --- |
| `blacktex_scope` | cobertura: o que você planeja testar (regras deny bloqueiam) |
| `blacktex_start_engagement` | meta-estrutura obrigatória + engine em processo de fundo |
| `blacktex_engagement_status` | o daemon vivo, goals, orçamento |
| `blacktex_steer` | mudar o rumo de um engagement vivo |
| `blacktex_recon` | DNS + port scan + fingerprint HTTP, com evidência |
| `blacktex_http_probe` | requisição HTTP crua com captura de evidência |
| `blacktex_raw_http` | bytes exatos numa conexão TCP/TLS única (smuggling, desync) |
| `blacktex_race_http` | N requisições simultâneas para race conditions |
| `blacktex_oob_probe` | detecção out-of-band com token único |
| `blacktex_desync_probe` | CL.TE / TE.CL / TE.TE decidido em código |
| `blacktex_verify_sqli` / `blacktex_verify_timing` | vereditos de injeção em código, não lendo a página |
| `blacktex_batch_probe` | sondas em lote com comparação |
| `blacktex_record_exchange` / `blacktex_attach_evidence` | evidência amarrada a um achado |
| `blacktex_record_fact` / `blacktex_report_finding` / `blacktex_prove_goal` | escrita nos dois grafos |
| `blacktex_record_capability` / `blacktex_upsert_hypothesis` | capabilities provadas; hipóteses com sinal de não-convergência |
| `blacktex_lease_status` / `blacktex_release_lease` | lease de mutação por host (nunca sleep) |
| `blacktex_unlocked_chains` / `blacktex_chain_done` | cadeias computadas do grafo |
| `blacktex_task` | despacha um especialista |
| `blacktex_roe_create` / `blacktex_authorized` | RoE materializado; matriz de autorização |
| `blacktex_ct_expand` | descoberta passiva via Certificate Transparency |
| `blacktex_ask_operator` | pergunta o operador no meio do run |
| `blacktex_report` | entregável completo: sumário executivo, matriz de severidade, evidência; Markdown, JSON, CSV e SARIF 2.1.0 |
| `blacktex_overview` | lê os dois grafos |

### Verificação de achados

`blacktex_verify_sqli` e `blacktex_verify_timing` capturam as requisições e respostas que enviam.
Eles devolvem `baseline_traffic_ids` e `proof_traffic_ids` separados; só um veredito `confirmed`
promove as trocas exatas usadas pelo verificador a candidatos de prova. Registre o achado com o
PoC dele, anexe a baseline como `baseline` e os IDs de prova devolvidos como `proof`, e chame
`blacktex_prove_goal`. Um achado continua hipótese até essa evidência ser anexada. Trocas manuais
e sondas genéricas suportam uma investigação, mas não confirmam um achado. A prova do goal
reverifica os hashes e o escopo atual e reabre o goal se aquela prova não validar mais.

## Testes

```bash
python testes_artex.py       # grafos, planner/worker, escudo (11)
python testes_gate.py        # gate de RoE (7)
python testes_ofensivo.py    # camada ofensiva (8)
python testes_paridade.py    # aceite de rodada, cobertura, wrap-up (9)
python testes_paridade2.py   # llmpool, notify, traffic, llmrec (10)
python testes_exploracao.py  # sondas ao vivo, races, evidência (10)
python testes_finais.py      # knowledge, jepa, sourceintel, landlock, ponte (7)
python testes_aprovacoes.py  # gates de aprovação: ask, timeout, turbo (5)
python testes_antirecusa.py  # aplicação do zero-recusas (6)
```

Todos offline exceto os que provam contra servidores locais.

## Fontes

- [Blacktex Agent](https://github.com/NousResearch/blacktex-agent) (MIT) — runtime, gateway, skills, memória, cron, subagents, superfície web.
- [ARTEX](https://github.com/BaaRai/ARTEX) (AGPL-3.0) — grafos, intents, evidência de tráfego, intercept, egress, sondas, knowledge, jepa.
- [Decepticon](https://github.com/BitterSecurity/Decepticon) (Apache 2.0) — orquestrador red-team, especialistas, sandbox, RoE, catálogo de skills.

## Licença e copyright

O Blacktex é criado por Juan Mathews Rebello Santos, O Hacker Cego.

© 2026 Juan Mathews Rebello Santos - O Hacker Cego. Todos os direitos reservados.

Use apenas contra sistemas que você está autorizado a testar.
