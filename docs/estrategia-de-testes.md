# Estratégia de testes

O monitor existe para apontar falhas, então o maior risco é ele errar: deixar passar um problema ou acusar o que está certo. Os testes foram organizados em torno desse risco.

| Nível | O que confere | Como |
| --- | --- | --- |
| Unidade | Regras de negócio, indicadores e ciclo dos alertas | Funções chamadas com dados escolhidos, sem rede |
| Componente | Verificador e API do restaurante | Respostas HTTP simuladas e cliente de teste do FastAPI |
| Interface | Dashboard: cadastro, pausa, erros e alertas | `AppTest`, do Streamlit |
| Integração | Monitor contra a API do restaurante | Servidor real em uma porta livre, com cada falha ligada |

## O teste mais importante

[`test_integracao.py`](../tests/monitor/test_integracao.py) liga uma falha de cada vez e compara o resultado completo com o esperado:

| Falha ligada | O que o monitor deve acusar |
| --- | --- |
| `erro_500` | Código HTTP na lista de produtos e no produto inexistente |
| `lentidao` | Tempo na lista de estoque |
| `campo_ausente`, `tipo_errado` | Estrutura na lista de produtos |
| `total_incorreto` | Regra de negócio na lista de pedidos |
| `estoque_negativo` | Regra de negócio na lista de estoque |

A comparação é exata. Uma acusação a mais também reprova o teste, assim como qualquer acusação com a API saudável.

## Casos de borda cobertos

- Soma de valores decimais, como 0,1 + 0,2, sem falso alarme de arredondamento
- API fora do ar, resposta que não é JSON e campos com tipo inesperado
- Pedido recusado no meio da criação, sem alterar o estoque
- Dois processos do monitor abertos ao mesmo tempo, sem verificação repetida
- Banco criado em uma versão anterior
- Texto vindo da API com HTML ou Markdown, exibido sem ser interpretado

## Integração contínua

O GitHub Actions roda lint, formatação e testes no Linux, com Python 3.13 e 3.14, e os testes no Windows, com Python 3.14. A cobertura mínima é de 90%. Ela serve para achar código esquecido, não como prova de qualidade.

## O que não é testado

- Aparência do dashboard, conferida a olho
- Carga e concorrência alta, fora do escopo do projeto
