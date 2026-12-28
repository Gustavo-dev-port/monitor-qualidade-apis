# Como cadastrar verificações

As verificações podem ser cadastradas pela tela do dashboard ou em um arquivo YAML, como o [exemplo do restaurante](../exemplos/restaurante.yaml).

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

Estes campos ficam no alto do arquivo e valem para a API inteira:

| Campo | O que faz |
| --- | --- |
| `nome`, `url_base` | Obrigatórios |
| `intervalo_s` | Segundos entre as verificações (padrão 60) |
| `limite_espera_s` | Espera máxima por uma resposta (padrão 10) |
| `falhas_para_alertar` | Falhas seguidas que abrem um alerta (padrão 3) |

Importar o YAML de novo atualiza as verificações de mesmo nome, mantém as pausas e não apaga nada.

O monitor envia de verdade as requisições cadastradas. Um `POST` válido cria dados na API verificada.
