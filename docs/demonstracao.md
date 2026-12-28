# Roteiro de demonstração (5 minutos)

Antes de começar, siga a seção "Como rodar" do README até o dashboard abrir. Para uma demonstração limpa, apague antes o `monitor.db` e o `restaurante.db`.

Deixe à vista o dashboard, em <http://127.0.0.1:8501>, e a documentação da API, em <http://127.0.0.1:8000/docs>.

## 1. API saudável (1 min)

- Na aba **Saúde**, mostre a disponibilidade em 100% e as seis verificações sem falha.
- Explique as cinco verificações: disponibilidade, código HTTP, tempo, estrutura JSON e regra de negócio.

## 2. Uma falha que o código 200 esconde (2 min)

- Em `/docs`, abra `PUT /falhas/{falha}`, escolha `total_incorreto` e envie `{"ativa": true}`.
- No dashboard, a verificação **Lista de pedidos** falha em até 15 segundos. A disponibilidade continua em 100%.
- Ponto principal: a API responde 200, com o JSON no formato certo, mas o total está errado. Um monitor que só olha o código HTTP não perceberia.
- Após três falhas seguidas, em cerca de 30 segundos, o alerta aparece no alto da página e no terminal. Ele não se repete.

## 3. Recuperação (1 min)

- Em `/docs`, use `DELETE /falhas` para desligar tudo.
- Na verificação seguinte, o alerta se encerra e o terminal mostra quanto tempo ele ficou aberto.

## 4. Cadastro e código (1 min)

- Na aba **Cadastro**, abra uma verificação e mostre que ela pode ser editada ou pausada sem mexer em código.
- Feche com o [`test_integracao.py`](../tests/monitor/test_integracao.py): ele repete essa demonstração, com as seis falhas, a cada envio de código.
