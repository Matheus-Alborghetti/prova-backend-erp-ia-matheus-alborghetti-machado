# Prova Back-end ERP IA

API de produtos e estoque em Python. Matheus Alborghetti Machado.

O projeto reúne uma consulta concorrente de resumo de pedido, um CRUD de produtos, autenticação JWT e um assistente que transforma perguntas sobre estoque em consultas ao PostgreSQL. O Redis é usado no cache do detalhe de produtos e na fila de alertas de estoque baixo, processada por um worker RQ.

## Execução

### 1. Preparar o ambiente

É necessário ter Docker com Compose. No Windows, abra o Docker Desktop e confirme que `docker version` mostra a seção `Server`. Execute os comandos a partir da pasta que contém `docker-compose.yml`. [Instalação do Docker Desktop no Windows](https://docs.docker.com/desktop/setup/install/windows-install/)

Na raiz do repositório, crie um arquivo `.env` com este formato:

```dotenv
POSTGRES_PASSWORD=SUBSTITUA_POR_UMA_SENHA_LOCAL
JWT_SECRET=SUBSTITUA_PELA_CHAVE_GERADA
AUTH_USUARIO=avaliador
AUTH_SENHA_HASH='SUBSTITUA_PELO_HASH_GERADO'
```

Escolha a senha local do banco antes de inicializar o PostgreSQL pela primeira vez. Se estiver usando um volume existente, use a senha com a qual ele foi inicializado. A senha de login da API é escolhida à parte, no comando que gera seu hash.

Você pode gerar a chave e o hash usando a própria imagem da API, sem configurar um Python fora do Docker:

```powershell
docker compose build api
docker compose run --rm --no-deps api python -c "import secrets; print(secrets.token_urlsafe(32))"
docker compose run --rm --no-deps api python -c "from getpass import getpass; from pwdlib import PasswordHash; print(PasswordHash.recommended().hash(getpass('Senha de demonstracao: ')))"
```

Cole a chave em `JWT_SECRET` e o hash inteiro em `AUTH_SENHA_HASH`, entre aspas simples. As aspas preservam os cifrões ao carregar a configuração pelo Compose. Mantenha o `.env` fora do Git. [Sintaxe de arquivos .env no Compose](https://docs.docker.com/compose/how-tos/environment-variables/variable-interpolation/#env-file-syntax)

### 2. Subir e conferir os serviços

```powershell
docker compose up -d --build --wait
docker compose ps
```

O Compose inicia PostgreSQL e Redis. A API espera os dois serviços responderem e executa `alembic upgrade head` antes de iniciar o Uvicorn. O worker começa a consumir a fila `estoque` quando a API passa no healthcheck. O esperado em `docker compose ps` é ver `db`, `redis` e `api` saudáveis e `worker` em execução. [Ordem de inicialização no Compose](https://docs.docker.com/compose/how-tos/startup-order/)

- Abra a [documentação interativa da API](http://127.0.0.1:8000/docs).
- Confira a revisão do banco com `docker compose exec -T api python -m alembic current`.
- Consulte o log do worker com `docker compose logs --tail 30 worker`.
- Pare os serviços com `docker compose stop`. Os dados do PostgreSQL são armazenados no volume `postgres_data`.

O banco começa vazio. O exemplo de cadastro abaixo cria um registro para demonstrar o fluxo.

### 3. Testar a API

**Resumo de pedido.** Acesse [GET /pedidos/123/resumo](http://127.0.0.1:8000/pedidos/123/resumo). A simulação do Financeiro ultrapassa o prazo nas duas tentativas. O JSON registra o timeout dessa fonte junto dos dados de Estoque e Cliente.

**Login e cadastro.** No PowerShell, use a senha de demonstração que você escolheu ao gerar o hash. Se configurar outro usuário no `.env`, ajuste `avaliador` no exemplo.

```powershell
$urlApi = 'http://127.0.0.1:8000'
$senha = Read-Host "Senha de demonstracao" -AsSecureString
$credencial = [pscredential]::new('avaliador', $senha)
$dadosLogin = @{
    usuario = $credencial.UserName
    senha = $credencial.GetNetworkCredential().Password
} | ConvertTo-Json
$login = Invoke-RestMethod -Uri "$urlApi/auth/login" -Method Post -ContentType 'application/json' -Body $dadosLogin -TimeoutSec 10 -ErrorAction Stop
$cabecalho = @{ Authorization = "Bearer $($login.access_token)" }

$dadosProduto = @{
    nome = 'Caneta demonstracao'
    preco = '3.50'
    quantidade_em_estoque = 3
} | ConvertTo-Json
$produto = Invoke-RestMethod -Uri "$urlApi/produtos" -Method Post -Headers $cabecalho -ContentType 'application/json' -Body $dadosProduto -TimeoutSec 20 -ErrorAction Stop
$produto
```

O cadastro retorna HTTP `201` e inclui ID e datas. Use o ID retornado para testar o detalhe e o cache:

```powershell
$urlProduto = "$urlApi/produtos/$($produto.id)"
Invoke-RestMethod -Uri $urlProduto -Headers $cabecalho -TimeoutSec 20
docker compose exec -T redis redis-cli TTL "produtos:v1:$($produto.id)"
docker compose logs --tail 30 worker
```

O Redis deve mostrar um TTL positivo logo após a consulta. O log deve registrar estoque baixo para o mesmo ID depois que a tarefa for processada. Após um `PUT`, é possível verificar a invalidação consultando o TTL antes de fazer um novo `GET`. Nesse intervalo, `-2` indica que a chave foi removida.

**Assistente.** No mesmo PowerShell, faça uma pergunta sobre os dados cadastrados:

```powershell
$perguntaJson = @{
    pergunta = 'Quais produtos estao com estoque abaixo de 10 unidades?'
} | ConvertTo-Json
Invoke-RestMethod -Uri "$urlApi/assistente/perguntas" -Method Post -Headers $cabecalho -ContentType 'application/json' -Body $perguntaJson -TimeoutSec 20 -ErrorAction Stop | ConvertTo-Json -Depth 5
```

A resposta informa `acao: "consultar_estoque"`, `limite: 10` e a lista de produtos encontrados. `tem_mais` indica se há resultados além dos 100 retornados. Perguntas fora do formato suportado recebem `422`. As rotas de produtos e do assistente exigem o token Bearer. Se receber `401` em um teste autenticado, faça o login novamente. A validade do token é de 30 minutos.

| Método e rota | Uso |
|---|---|
| `GET /pedidos/{pedido_id}/resumo` | Agregar dados simulados de estoque, financeiro e clientes. |
| `POST /auth/login` | Validar a credencial de demonstração e emitir o JWT. |
| `POST /produtos` | Cadastrar um produto. |
| `GET /produtos` | Listar com `pagina`, `tamanho`, `nome`, `preco_minimo`, `preco_maximo` e `estoque_abaixo_de`. |
| `GET /produtos/{produto_id}` | Consultar um produto por ID, com cache Redis. |
| `PUT /produtos/{produto_id}` | Atualizar nome, preço e quantidade em estoque. |
| `DELETE /produtos/{produto_id}` | Excluir um produto. |
| `POST /assistente/perguntas` | Interpretar uma pergunta sobre estoque e consultar o PostgreSQL. |

## Questão 1 · Arquitetura e organização de um ERP

**Responsabilidades.** Eu separaria Pedidos, Estoque, Financeiro e Clientes pelo dado que cada serviço controla. Pedidos manteria itens e estados do pedido. Estoque cuidaria de saldo, reservas e baixas. Financeiro registraria cobranças e pagamentos. Clientes manteria o cadastro e forneceria os dados necessários aos demais módulos. Cada serviço seria responsável pelas gravações em seu domínio.

**Comunicação.** Usaria REST quando quem faz a chamada precisa do resultado imediato. Por exemplo, consultar dados do cliente para montar uma tela ou pedir ao Estoque a confirmação de uma reserva. A reserva precisa ser decidida pelo serviço de Estoque, dentro de uma transação, para evitar vender a mesma unidade a dois pedidos. Para ações que podem continuar em segundo plano, usaria uma fila durável. Eventos como `EstoqueReservado` e `PagamentoConfirmado` permitem atualizar o pedido conforme cada etapa termina. Eu manteria um estado pendente enquanto o fluxo estiver incompleto e usaria identificadores de evento para lidar com entregas repetidas.

**PostgreSQL e Redis.** O PostgreSQL guardaria os dados transacionais de cada módulo. Chaves, restrições e transações protegeriam operações como alteração de saldo. O Redis serviria para cache de leituras frequentes e para tarefas em segundo plano, como o alerta deste projeto. Para eventos críticos de negócio, eu exigiria persistência, confirmação de consumo e reprocessamento. Uma opção é usar uma fila durável com uma tabela de saída na mesma transação que grava o pedido, evitando perder o evento entre a gravação e a publicação.

**Gateway.** Eu usaria um gateway como Kong para direcionar as chamadas externas aos serviços e centralizar políticas como autenticação na entrada e limitação de requisições. Cada serviço continuaria responsável por decidir se o usuário pode executar uma operação no seu domínio. [Kong Gateway](https://developer.konghq.com/gateway/)

**Observabilidade.** Eu incluiria o ID do pedido e um identificador de correlação nos logs estruturados, propagando o contexto pelas chamadas HTTP e pelas mensagens. Usaria OpenTelemetry para rastrear um pedido entre serviços e Prometheus com Grafana para acompanhar latência, taxa de erro e idade da tarefa mais antiga na fila. Minhas primeiras prioridades seriam falhas em reservas e pagamentos, pedidos presos em estados intermediários e alertas que deixaram de ser processados. [Sinais do OpenTelemetry](https://opentelemetry.io/docs/concepts/signals/) · [Prometheus](https://prometheus.io/docs/introduction/overview/)

## Questão 2 · Estrutura de um serviço FastAPI

Eu organizaria o projeto por responsabilidade e criaria novas camadas conforme o domínio precisasse delas.

| Camada | Responsabilidade | Exemplo no projeto |

| Aplicação | Configurar a API e registrar os routers. | `main.py` |
| Rotas | Tratar a requisição HTTP, autenticação e códigos de resposta. | `routers/` |
| Schemas | Validar entradas e definir o contrato de saída. | `schemas/produto.py` |
| Modelos e persistência | Mapear tabelas, abrir conexões e manter o histórico do esquema. | `models/`, `database.py`, `migrations/` |
| Regras e tarefas | Interpretar uma pergunta ou executar uma ação de negócio em segundo plano. | `assistente_estoque.py` e `tarefas.py` |
| Integrações | Configurar a fila, o cache e a autenticação. | `fila.py`, `cache.py` e `seguranca.py` |

Em um serviço maior, eu moveria as operações de negócio dos routers para uma camada de serviços e concentraria as consultas repetidas em repositórios. Assim, uma regra de estoque pode ser exercitada sem requisição HTTP, e uma consulta pode ser validada em testes de integração com PostgreSQL. A separação segue o princípio de responsabilidade única. [Organização de projetos FastAPI](https://fastapi.tiangolo.com/tutorial/bigger-applications/)

## Questão 3 · asyncio, threads e processos

| Abordagem | Quando eu escolheria | Exemplo no ERP |

| `asyncio` | Muitas operações de I/O com bibliotecas assíncronas. Uma rotina cede execução ao aguardar I/O, permitindo que as outras avancem. | Consultar Estoque, Financeiro e Clientes para montar o resumo de um pedido. |
| `threading` | I/O com uma biblioteca síncrona que bloqueia enquanto aguarda. | Fazer várias consultas independentes a uma integração legada usando um cliente HTTP síncrono. |
| `multiprocessing` | Trabalho pesado de CPU que pode ser dividido. Processos separados permitem usar vários núcleos, com custo de criação e troca de dados. | Gerar em paralelo os relatórios PDF pesados de diferentes filiais em um fechamento. |

No CPython com GIL, threads costumam ajudar quando passam boa parte do tempo esperando por I/O. Para trabalho Python intensivo em CPU, eu avaliaria processos e mediria o ganho antes de acrescentar complexidade. [Concorrência em Python](https://docs.python.org/3.13/library/concurrency.html) · [Executores de threads e processos](https://docs.python.org/3.13/library/concurrent.futures.html)

## Questão 4 · Concorrência, timeout e retry

Usei `asyncio.gather` porque as três fontes são independentes. A rota pode iniciar as três esperas juntas. Cada fonte recebe `0,7 s` por tentativa via `asyncio.wait_for` e tem direito a uma repetição em caso de timeout. Ao esgotar as duas tentativas, a falha vira um resultado da própria fonte.

Na chamada HTTP, verifiquei o cenário em que o Financeiro falha duas vezes e as outras fontes respondem. Em separado, testei uma função que excedia o limite na primeira tentativa e respondia dentro do prazo na segunda. [Corrotinas e tarefas](https://docs.python.org/3.13/library/asyncio-task.html)

## Questões 6 e 7 · Decisões da implementação

Usei Pydantic para validar os dados da API e SQLAlchemy com psycopg para persistir em PostgreSQL. O preço é representado em decimal, e as restrições da tabela reforçam que preço e estoque não podem ser negativos. A listagem aplica todos os filtros antes da paginação e ordena por ID. Para atualizar, o `PUT` recebe os três campos editáveis.

O JWT usa HS256 com expiração, e o login usa uma conta local de demonstração com senha armazenada como hash Argon2. A consulta por ID usa o Redis com validade de 60 segundos. Atualizações e exclusões invalidam a chave depois da confirmação no PostgreSQL. Cadastros e atualizações com estoque abaixo de dez podem gerar uma tarefa. O worker consulta o estoque atual e registra o alerta se o limite ainda for atendido.

O PostgreSQL é a fonte dos dados. Se o cache estiver indisponível, a API pode consultar o banco, e uma chave antiga pode continuar visível até expirar se a invalidação falhar. Se o envio ao Redis falhar após gravar o produto, a aplicação registra a falha e o alerta pode deixar de ser emitido. Para um alerta cuja entrega fosse crítica, eu registraria a intenção de envio na transação do produto e faria uma publicação recuperável, usando o padrão outbox.

O Dockerfile é compartilhado pela API e pelo worker. O Compose coordena a inicialização das dependências e aplica a migração no início da API. A demonstração foi exercitada no Windows com o Docker Desktop, incluindo autenticação, cadastro, invalidação do cache e processamento de um alerta pelo worker.

## Questão 8 · Consulta por linguagem natural

A regra aceita formatos de pergunta em português sobre produtos abaixo de um limite de estoque. Primeiro normaliza a frase e extrai o número. Em seguida, cria a ação `consultar_estoque` com um argumento inteiro. A rota usa a mesma condição de estoque da listagem de produtos e devolve JSON com os registros do PostgreSQL. A execução é local e usa interpretação por regras.

## Questão 9 · Evolução para um modelo e uso de MCP

**Tool calling.** Eu manteria uma interface para interpretar a entrada e outra para executar a ação validada. A primeira pode usar a regra atual ou um modelo hospedado internamente. Para o modelo, eu descreveria uma ferramenta `consultar_estoque` com um parâmetro obrigatório `limite`, inteiro entre `0` e `2_147_483_647`. A proposta `{"limite":10}` passaria pelo servidor antes de virar uma chamada ao ERP. Uma ferramenta futura como `criar_pedido` poderia exigir `cliente_id` e uma lista de itens com `produto_id` e quantidade positiva. O serviço de Pedidos validaria esses argumentos e as regras de negócio antes de gravar. [Especificação de ferramentas do MCP](https://modelcontextprotocol.io/specification/2025-11-25/server/tools)

**Quando usaria MCP.** Se diferentes assistentes precisassem acessar as mesmas ferramentas do ERP, eu avaliaria usar MCP para que esses clientes descobrissem e chamassem as ferramentas pelo mesmo protocolo. O cliente MCP ficaria na aplicação do assistente. Um servidor MCP na camada de integração chamaria as APIs dos módulos de Estoque ou Pedidos, respeitando as permissões do usuário. Para a consulta de estoque já implementada, o contrato atual permite que a aplicação chame sua própria regra diretamente. [Arquitetura do MCP](https://modelcontextprotocol.io/docs/learn/architecture)

**Controles de execução.** Eu manteria uma lista de ferramentas permitidas, validaria argumentos e começaria por ferramentas de leitura. Ações destrutivas exigiriam autorização e confirmação do usuário para o recurso e os argumentos específicos. Para erros de interpretação, distinguiria formato de intenção. Um limite de cem pode ter formato válido mesmo quando a pessoa pediu dez. A resposta mostraria o limite efetivamente usado, e a aplicação pediria esclarecimento quando a pergunta estivesse ambígua.

**Custo, latência e falhas.** Eu mediria separadamente a latência de interpretação, a duração da ferramenta e o tempo total, além de registrar volume de tokens, timeouts e falhas de validação. Os logs de produção teriam identificadores de correlação e metadados da chamada. Qualquer amostra de prompt ou resposta passaria por remoção de dados sensíveis e controle de acesso. Para consultas repetidas, consideraria cache com TTL curto e chave que preserve o contexto de autorização. Se o modelo falhasse, manteria a regra determinística para as perguntas suportadas e informaria quando a consulta não pudesse ser interpretada.

## Questão 10 · Avaliar e aprender Go

Ainda não trabalhei com Go. Se a equipe sugerisse a linguagem, minha primeira reação seria entender o motivo da escolha e o que o serviço precisa melhorar. Pela minha experiência com desenvolvimento e banco de dados, eu começaria observando onde o processamento demora mais. Por exemplo, se a maior parte da espera estiver na gravação no banco, eu testaria gravar os eventos em lote antes de propor uma mudança de linguagem.

Go me parece uma opção razoável para um serviço que precisa lidar com muitos eventos ao mesmo tempo. Para avaliar se faz sentido nesse caso, eu compararia um protótipo em Go com uma solução em Python, usando a mesma carga. Olharia quanto tempo os eventos levam para ser processados e quantos o serviço consegue processar por segundo. Se a diferença fosse pequena, eu levaria esses resultados para a equipe e discutiria se vale a pena manter o serviço em outra linguagem.

Para começar, eu estudaria o básico de Go e implementaria um fluxo pequeno: receber um evento, validar os dados e gravar no banco. Depois, escreveria alguns testes e pediria a revisão de alguém da equipe com experiência na linguagem. Assim, eu aprenderia Go em cima de uma tarefa concreta e teria uma primeira versão que a equipe poderia avaliar.

## Questão 11 · Portfólio

[Perfil de Matheus Alborghetti no GitHub](https://github.com/Matheus-Alborghetti)
No projeto PythonScripts, desenvolvi um script para importar dados de planilhas Excel para o PostgreSQL. Usei pandas para ler o arquivo e SQLAlchemy para gravar os dados, facilitando a carga sem precisar inserir os registros manualmente. Hoje, eu validaria as colunas antes da importação e registraria quais linhas falharam para facilitar a correção da planilha. Repositório ([PythonScripts](https://github.com/Matheus-Alborghetti/PythonScripts))

## Uso de IA

Usei o ChatGPT durante o desenvolvimento para dividir a implementação em etapas de acordo com o enunciado, discutir opções e receber exemplos de aplicação e bibliotecas utilizadas. Esse apoio incluiu os exemplos de concorrência e retry, rotas, autenticação, cache e fila. A IA também ajudou a organizar o guia de estudo.

Apliquei e ajustei os trechos no meu ambiente, investiguei os erros pelo terminal e validei fluxos da aplicação. Entre os testes que executei estão a resposta parcial do resumo, o acesso com e sem JWT, a atualização que remove a chave do Redis, a tarefa de estoque baixo processada no Docker e a consulta do assistente com dados do PostgreSQL. O guia foi consolidado depois dessas etapas para que eu pudesse revisar as decisões e reproduzir os testes.

