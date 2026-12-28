# API de demonstração

API fictícia de um restaurante, feita em FastAPI. O README mostra como iniciá-la; a documentação interativa fica em <http://127.0.0.1:8000/docs>.

O banco `restaurante.db` é criado na primeira execução, com dados fictícios e um pedido de exemplo. Para recomeçar do zero, pare a API e apague esse arquivo.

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
