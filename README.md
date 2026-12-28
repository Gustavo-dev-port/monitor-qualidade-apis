# Monitor de qualidade de APIs

[![CI](https://github.com/Gustavo-dev-port/monitor-qualidade-apis/actions/workflows/ci.yml/badge.svg)](https://github.com/Gustavo-dev-port/monitor-qualidade-apis/actions/workflows/ci.yml)

Monitor em Python que verifica APIs em intervalos regulares e avisa quando algo deixa de funcionar. Além do código HTTP e do tempo de resposta, ele confere a estrutura do JSON e as regras de negócio, e por isso encontra erros em respostas que parecem corretas.

![Dashboard com um alerta aberto na lista de pedidos](docs/imagens/dashboard.png)

- **Verificações:** disponibilidade, código HTTP, tempo, estrutura (JSON Schema) e regras de negócio
- **Dashboard:** indicadores de saúde, evolução por endpoint e cadastro pela tela
- **Alertas:** um aviso após falhas seguidas e outro na recuperação, sem repetição
- **Terminal:** execução sob demanda, com relatório HTML e código de saída para scripts e CI

O projeto inclui uma API fictícia de restaurante, com seis falhas que podem ser ligadas e desligadas. Assim, dá para ver o monitor em ação sem depender de nenhum sistema externo.

## Como rodar

É preciso ter [Git](https://git-scm.com/downloads) e [Python](https://www.python.org/downloads/) 3.13 ou mais recente. Os comandos são para o PowerShell, no Windows. No Linux e no macOS, use `python3` no lugar de `python`, `.venv/bin/` no lugar de `.venv\Scripts\` e `export RESTAURANTE_MODO_FALHA=1` para a variável de ambiente.

**1. Instale**

```powershell
git clone https://github.com/Gustavo-dev-port/monitor-qualidade-apis.git
cd monitor-qualidade-apis
python -m venv .venv
.venv\Scripts\python -m pip install -e ".[dev]"
```

**2. Inicie a API do restaurante, com as falhas disponíveis**

```powershell
$env:RESTAURANTE_MODO_FALHA = "1"
.venv\Scripts\python -m uvicorn --factory restaurante_api.app:criar_app
```

**3. Em outro terminal, na mesma pasta, abra o monitor**

```powershell
.venv\Scripts\monitor-apis importar exemplos\restaurante.yaml
.venv\Scripts\monitor-apis dashboard
```

O dashboard abre em <http://127.0.0.1:8501> e verifica as APIs enquanto estiver aberto. Para encerrar, pressione `Ctrl+C`. A importação só precisa ser feita uma vez.

Agora siga o [roteiro de demonstração](docs/demonstracao.md), que leva cinco minutos.

## Comandos

| Comando | O que faz |
| --- | --- |
| `monitor-apis dashboard` | Abre o dashboard e agenda as verificações |
| `monitor-apis agendar` | Agenda as verificações sem abrir o dashboard |
| `monitor-apis importar arquivo.yaml` | Copia um cadastro YAML para o banco |
| `monitor-apis verificar arquivo.yaml` | Verifica uma vez e gera o `relatorio.html` |
| `monitor-apis historico` | Lista as últimas execuções |

O `verificar` termina com o código 0 quando tudo passou, 1 quando houve falha e 2 quando o cadastro ou os arquivos têm problema.

## Arquitetura

```mermaid
flowchart LR
    yaml[Cadastro em YAML] -->|importar| banco[(SQLite)]
    painel[Dashboard em Streamlit] <-->|cadastro e indicadores| banco
    agendador[Agendador] -->|lê o que verificar| banco
    agendador --> verificador[Verificador]
    verificador -->|HTTP| api[API monitorada]
    verificador -->|resultados| historico[Histórico e alertas]
    historico --> banco
```

| Pasta | Conteúdo |
| --- | --- |
| `src/monitor_apis` | O monitor: verificador, regras, agendador, alertas e dashboard |
| `src/restaurante_api` | A API de demonstração, que não depende do monitor |
| `exemplos` | Cadastro das verificações do restaurante |
| `tests` | Testes das duas partes e da integração entre elas |

**Tecnologias:** Python, FastAPI, HTTPX, Pydantic, JSON Schema, SQLite, Streamlit, Pytest, Ruff e GitHub Actions.

## Indicadores

| Indicador | Como é calculado |
| --- | --- |
| Disponibilidade | Verificações em que a API respondeu com o código HTTP esperado |
| Sem falhas | Verificações que passaram em tudo |
| Tempo mediano e p95 | Só respostas recebidas; o p95 cobre 95% delas |

## Testes

```powershell
.venv\Scripts\python -m pytest --cov
.venv\Scripts\python -m ruff check .
```

Os testes de integração ligam cada falha da API e conferem se o monitor acusa exatamente o que deveria, sem falsos alarmes. A [estratégia de testes](docs/estrategia-de-testes.md) explica o que é coberto e o que ficou de fora.

## Decisões de projeto

- **Preços em centavos no banco.** Somar inteiros evita erros de arredondamento.
- **Pedidos em transação.** Se um item for recusado, nem o pedido nem o estoque mudam.
- **Verificações em YAML.** Um QA cadastra endpoints sem escrever código, e o Git guarda as mudanças.
- **Sem falhas em cascata.** Se o código HTTP está errado, o corpo não é conferido; se a estrutura está errada, as regras não rodam. Assim, cada problema aparece uma vez.
- **Falhas em um middleware.** As rotas de negócio ficam livres de código de teste.
- **Um alerta por problema.** O aviso sai quando o problema começa e quando termina. Repetir a cada verificação faria as pessoas ignorarem os alertas.

## Limites

O monitor foi feito para uso local. Ele só verifica enquanto está aberto, não tem login e, por isso, o dashboard só aceita acesso do próprio computador.

## Mais documentação

- [Como cadastrar verificações](docs/cadastro.md)
- [API de demonstração e falhas controladas](docs/api-de-demonstracao.md)
- [Estratégia de testes](docs/estrategia-de-testes.md)
- [Roteiro de demonstração](docs/demonstracao.md)
