# Monitor de qualidade de APIs

Projeto em Python para verificar a saúde de APIs: disponibilidade, tempo de resposta, estrutura JSON e regras de negócio.

**Situação atual:** o monitor verifica as APIs em intervalos regulares, grava o histórico e mostra a saúde de cada endpoint em um dashboard. Também roda sob demanda no terminal, com relatório HTML.

- [x] Etapa 1: API de um restaurante fictício, com falhas controladas
- [x] Etapa 2: monitor no terminal, histórico em SQLite e relatório HTML
- [x] Etapa 3: agendamento e dashboard em Streamlit
- [ ] Etapa 4: alertas e roteiro de demonstração

## Como rodar a API de demonstração

É preciso ter Python 3.13 ou mais recente. Os comandos abaixo são para o PowerShell, no Windows.

```powershell
python -m venv .venv
.venv\Scripts\python -m pip install -e ".[dev]"
.venv\Scripts\python -m uvicorn --factory restaurante_api.app:criar_app
```

No Linux e no macOS, troque `.venv\Scripts\python` por `.venv/bin/python`.

Abra <http://127.0.0.1:8000/docs> para ver e testar os endpoints. O banco `restaurante.db` é criado na primeira execução, com dados fictícios. Para recomeçar do zero, pare a API e apague esse arquivo.

## Como rodar o monitor

Com a API no ar, abra outro terminal na pasta do projeto:

```powershell
.venv\Scripts\monitor-apis verificar exemplos\restaurante.yaml
.venv\Scripts\monitor-apis historico
```

O primeiro comando mostra o resultado, grava a execução em `monitor.db` e cria o `relatorio.html`. O segundo lista as últimas execuções. As opções `--banco` e `--relatorio` mudam o local dos arquivos.

O código de saída permite usar o monitor em scripts e no CI: 0 quando tudo passou, 1 quando houve falha e 2 quando o cadastro ou os arquivos têm problema.

Se você já tinha um `restaurante.db` da etapa 1, apague-o antes. O banco novo começa com um pedido de exemplo, que a verificação de pedidos precisa encontrar.

### Dashboard e agendamento

```powershell
.venv\Scripts\monitor-apis importar exemplos\restaurante.yaml
.venv\Scripts\monitor-apis dashboard
```

O primeiro comando copia o YAML para o banco e só precisa rodar uma vez. O segundo abre o dashboard em <http://127.0.0.1:8501> e verifica as APIs enquanto estiver aberto. Para encerrar, pressione `Ctrl+C`.

- **Saúde:** disponibilidade, tempo mediano e p95, evolução do tempo de resposta e falhas recentes. A página se atualiza sozinha.
- **Cadastro:** inclui, edita e pausa endpoints, e muda o intervalo de cada API.

Para agendar sem abrir o dashboard, use `monitor-apis agendar`. Os dois podem rodar juntos sem repetir verificações.

Depois da importação, o dashboard usa o que está no banco. Importar o YAML de novo atualiza as verificações de mesmo nome e mantém as pausas.

| Indicador | Como é calculado |
| --- | --- |
| Disponibilidade | Verificações em que a API respondeu com o código HTTP esperado |
| Sem falhas | Verificações que passaram em tudo |
| Tempo mediano e p95 | Só respostas recebidas; o p95 cobre 95% delas |

O dashboard não tem login e só aceita acesso do próprio computador.

### Como cadastrar uma verificação

Cada item de `verificacoes` no YAML descreve uma requisição e o que se espera dela:

```yaml
- nome: Lista de estoque
  rota: /estoque
  status_esperado: 200
  tempo_maximo_ms: 500
  estrutura:
    type: array
    items:
      type: object
      required: [quantidade]
  regras:
    - { tipo: minimo, campo: quantidade, valor: 0 }
```

| Campo | O que faz |
| --- | --- |
| `nome`, `rota` | Obrigatórios; o nome não pode se repetir |
| `metodo`, `corpo` | Método HTTP (padrão `GET`) e JSON a enviar |
| `status_esperado` | Código HTTP esperado (padrão 200) |
| `tempo_maximo_ms` | Tempo máximo de resposta |
| `estrutura` | [JSON Schema](https://json-schema.org/learn) que a resposta deve seguir |
| `regras` | `minimo`: o campo não fica abaixo de um valor. `soma`: o campo é igual à soma dos itens de uma lista |

No nível da API, `intervalo_s` define o intervalo entre verificações (padrão 60) e `limite_espera_s`, a espera máxima por resposta (padrão 10).

O monitor envia de verdade as requisições cadastradas. Um `POST` válido cria dados na API verificada.

## Endpoints da API de demonstração

| Método e rota | O que faz |
| --- | --- |
| `GET /saude` | Informa se a API está no ar |
| `GET /produtos`, `GET /produtos/{id}` | Lista ou busca produtos |
| `POST /produtos` | Cadastra um produto |
| `GET /estoque`, `GET /estoque/{id}` | Lista ou consulta o estoque |
| `PUT /estoque/{id}` | Define a quantidade em estoque |
| `GET /pedidos`, `GET /pedidos/{id}` | Lista ou busca pedidos |
| `POST /pedidos` | Cria um pedido e baixa o estoque |
| `POST /pedidos/{id}/cancelar` | Cancela o pedido e devolve o estoque |

Entradas inválidas recebem 422, recursos inexistentes recebem 404, e conflitos, como estoque insuficiente, recebem 409.

## Falhas controladas

O modo de falha vem desligado. Com ele ligado, as rotas `/falhas` aceitam apenas acesso do próprio computador.

```powershell
$env:RESTAURANTE_MODO_FALHA = "1"
.venv\Scripts\python -m uvicorn --factory restaurante_api.app:criar_app
```

Em `/docs`, use `PUT /falhas/{falha}` com `{"ativa": true}` para ligar uma falha e `DELETE /falhas` para desligar todas.

| Falha | Efeito nas consultas (`GET`) |
| --- | --- |
| `erro_500` | Produtos respondem com erro 500 |
| `lentidao` | Estoque demora 1,5 s a mais |
| `campo_ausente` | Produtos vêm sem `preco` |
| `tipo_errado` | `preco` vem como texto |
| `total_incorreto` | O total do pedido não bate com a soma dos itens |
| `estoque_negativo` | A quantidade em estoque vem negativa |

As falhas mudam só a resposta, nunca o banco. Ao desligá-las, a API volta ao normal.

## Testes

```powershell
.venv\Scripts\python -m pytest --cov
.venv\Scripts\python -m ruff check .
```

O GitHub Actions roda os mesmos testes no Python 3.13 e no 3.14 a cada envio para a `main` e em cada pull request.

Os testes de integração sobem a API do restaurante, ligam cada falha e conferem se o monitor acusa exatamente o que deveria. Com a API saudável, ele não pode acusar nada.

## Decisões de projeto

- **Preços em centavos no banco.** Somar inteiros evita erros de arredondamento.
- **Pedidos em transação.** Se um item for recusado, nem o pedido nem o estoque mudam.
- **Verificações em YAML.** Um QA cadastra endpoints sem escrever código, e o Git guarda as mudanças.
- **Sem falhas em cascata.** Se o código HTTP está errado, o corpo não é conferido; se a estrutura está errada, as regras não rodam. Assim, cada problema aparece uma vez.
- **Falhas em um middleware.** As rotas de negócio ficam livres de código de teste.
