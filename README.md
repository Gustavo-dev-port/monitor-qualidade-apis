# Monitor de qualidade de APIs

Projeto em Python para verificar a saúde de APIs: disponibilidade, tempo de resposta, estrutura JSON e regras de negócio.

**Situação atual:** a API de demonstração está pronta. O monitor é a próxima etapa.

- [x] Etapa 1: API de um restaurante fictício, com falhas controladas
- [ ] Etapa 2: monitor no terminal, histórico em SQLite e relatório HTML
- [ ] Etapa 3: agendamento e dashboard em Streamlit
- [ ] Etapa 4: alertas e roteiro de demonstração

## Como rodar

É preciso ter Python 3.13 ou mais recente. Os comandos abaixo são para o PowerShell, no Windows.

```powershell
python -m venv .venv
.venv\Scripts\python -m pip install -e ".[dev]"
.venv\Scripts\python -m uvicorn --factory restaurante_api.app:criar_app
```

No Linux e no macOS, troque `.venv\Scripts\python` por `.venv/bin/python`.

Abra <http://127.0.0.1:8000/docs> para ver e testar os endpoints. O banco `restaurante.db` é criado na primeira execução, com dados fictícios. Para recomeçar do zero, pare a API e apague esse arquivo.

## Endpoints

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
.venv\Scripts\python -m pytest --cov=restaurante_api
.venv\Scripts\python -m ruff check .
```

O GitHub Actions roda os mesmos testes no Python 3.13 e no 3.14 a cada envio para a `main` e em cada pull request.

## Decisões de projeto

- **Preços em centavos no banco.** Somar inteiros evita erros de arredondamento.
- **Pedidos em transação.** Se um item for recusado, nem o pedido nem o estoque mudam.
- **Falhas em um middleware.** As rotas de negócio ficam livres de código de teste.
