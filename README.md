## Questão 4 — Resumo do pedido

A rota `GET /pedidos/{pedido_id}/resumo` reúne os dados simulados de
Estoque, Financeiro e Cliente. A implementação está em
`routers/resumo_pedido.py`.

Usei `asyncio.gather` porque as três consultas são independentes e podem
esperar por suas respostas ao mesmo tempo. Cada tentativa tem um prazo
de 0,7 segundo. Em caso de timeout, repito a consulta uma vez para dar
chance de recuperação sem prolongar a espera indefinidamente.

### Como conferir a resposta parcial

Com a API rodando, acesse `http://127.0.0.1:8000/pedidos/123/resumo`.
O Financeiro simula uma demora de 1,2 segundo em cada tentativa. Por isso,
o trecho abaixo aparece dentro de `resumo`, junto com os dados de
Estoque e Cliente.

```json
"financeiro": {"erro": "Timeout", "tentativas": 2}
```

Também testei a função de retry separadamente. Simulei uma primeira
tentativa de 1,2 segundo e uma segunda de 0,2 segundo. A primeira estourou
o prazo e a segunda devolveu os dados do pagamento.