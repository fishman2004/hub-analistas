# Painéis de dados (fase 5)

A TV mostra as metas de venda e de positivação do mês, por pasta (A a G) e no total, **só com gráficos e porcentagens**. Valores em reais, quantidades e nomes de vendedores, clientes ou supervisores nunca saem do PC da sala: o Hub lê as planilhas, calcula e manda para a TV apenas o percentual de cada pasta. (Regra do gestor: muita gente passa pela sala.)

## A pasta dos painéis

As planilhas ficam numa pasta só delas. Sem configurar nada, é a pasta **`Painéis`** ao lado do banco do Hub (`%LOCALAPPDATA%\Hub\Painéis`). Um administrador pode trocar por outra pasta, inclusive da rede, em **Configurações → Painéis de dados**.

Há três jeitos de colocar os arquivos lá:

1. **Salvar ou exportar direto na pasta**, com os nomes abaixo (é o jeito para atualizar com frequência).
2. **Enviar pelo app**, na página **Painéis** (só administradores). O Hub grava com o nome certo, seja qual for o nome do arquivo enviado.
3. **A 8081 direto do Google Drive** (fase 22): o Hub baixa sozinho a planilha que a automação do gestor salva no Drive. Como ligar: [drive-8081.md](drive-8081.md).

A página **Painéis** mostra a pasta, se cada planilha foi lida (e quantas linhas), quando foi atualizada e o motivo de qualquer erro. Quando um arquivo muda, a TV atualiza em poucos segundos.

## Os arquivos

Cada arquivo pode ser `.xlsx`, `.xlsm` ou `.csv`. O Hub usa a **primeira aba** e a **primeira linha com conteúdo** como cabeçalho. Os nomes das colunas não precisam ter acento nem maiúsculas iguais ("META POSITIVAÇÃO" = "Meta positivacao"), e colunas a mais são ignoradas (e nem são guardadas). Exemplos com dados fictícios estão em [`tools/exemplos/`](../tools/exemplos).

| Nome do arquivo (sem a extensão) | Colunas que o Hub usa |
|---|---|
| `(BASE) - Metas Polybalas - Totais` | `PASTA`, `META` (financeiro do mês), `CARTEIRA` (meta de positivação). Uma linha por pasta e a linha `PLB` com o total |
| `(BASE) - Metas Polybalas - Fornecedores` | `ID FORN`, `META FINANCEIRA`: meta financeira do mês de cada fornecedor (a pasta dele vem da planilha de fornecedores) |
| `(BASE) - Produtos Focos KPI's` | `ID PRODUTO`, `PRODUTO FOCO` |
| `(BASE) - Fornecedores Polybalas` | `ID FORNECEDOR`, `FORNECEDOR`, `FORNECEDOR II`, `PASTA` |
| `(BASE) - Metas Polybalas - KPI's e Produtos Focos` | `ID` (do vendedor), `PRODUTO FOCO`, `CLASSIFICACAO`, `META`, `META II` |
| `(BASE) - Metas Polybalas - Televendas` (opcional) | `PASTA`, `META` (financeiro do mês), `CARTEIRA` (meta de positivação): a meta do Televendas com os fornecedores de cada pasta. Sem ela, o Hub estima (ver "Televendas na TV") |
| `(DADOS) - 8081 - Vendas` | `DATA PEDIDO`, `ID CLIENTE`, `ID PRODUTO`, `ID FORNECEDOR`, `VALOR`, `NOME RCA` e `NOME SUPERVISOR` (só para saber a pasta do vendedor). `NUMERO PEDIDO` é opcional: sem ele, só as telas de e-commerce ficam de fora |
| `(BASE) - 335 - Pedidos Polybalas` (opcional, `.TXT` ou `.csv`) | Sem cabeçalho, separada por vírgula, como o sistema exporta: a **1ª coluna** é o número do pedido e a **17ª** o emitente. As outras colunas são ignoradas. Ver "E-commerces na TV" |

**Formatos aceitos:**
- CSV separado por `;` (o padrão do Excel em português), `,` ou tabulação; em UTF-8 ou no padrão do Windows.
- Números como o Excel brasileiro escreve (`1.234,56`) ou como ele guarda (`1234.56`). Célula vazia vale 0.
- Datas `dd/mm/aaaa` (com ou sem hora) ou data de verdade do Excel.

## Como o Hub calcula

- **Mês:** o mês da venda mais recente do arquivo 8081. Vendas de outros meses que estiverem no arquivo não contam.
- **Todas as posições de pedido contam** (L liberado, B bloqueado, M montado, F faturado). O pedido cancelado já não vem na extração do sistema.
- **Pasta = o que o pessoal da pasta vendeu**, de qualquer fornecedor. A referência é o supervisor na 8081: "A-XX (NOME)" é da pasta A, "G- FARMA (NOME)" do Canal Farma (G) e "P-TELEVENDAS (NOME)" do Televendas. Se o supervisor não tiver a letra, vale a do começo do nome do vendedor ("A-XX-07- NOME"). O Hub só olha os nomes para tirar essa letra; eles não ficam guardados nem vão para a TV.
- **Vendedor sem pasta no nome:** a venda conta na pasta do fornecedor (planilha de fornecedores, `ID FORNECEDOR` → `PASTA`), e a página Painéis avisa quantas linhas foram assim. Sem pasta pelo vendedor nem pelo fornecedor, a venda conta só no total.
- **Total = tudo**, venha de onde vier: todas as vendas do arquivo.
- **Metas:** vêm da planilha Totais: `META` é a meta financeira e `CARTEIRA` a meta de positivação de cada pasta. A linha `PLB` é o total da empresa (sem ela, o total é a soma das pastas). Toda pasta da planilha Totais aparece nas telas.
- **Televendas (TLV):** vende de todos os fornecedores e tem linha própria na planilha Totais. A venda é do Televendas quando o `NOME RCA` tem `TLV` (ex.: "P-TLV- ...") ou o nome tem `TELEVENDAS` (ex.: supervisor "P-TELEVENDAS (...)"). Conta na TLV e no total.
- **Financeiro:** soma de `VALOR` dividida pela `META`, na pasta (vendas da equipe dela) e no total (todas).
- **Positivação** é a contagem distinta de `ID CLIENTE` do mês, como a empresa conta: o cliente que comprou de 2 fornecedores da pasta é **1 positivação para a pasta e 1 para o total**, sem acumular. Pedidos repetidos e vendedores diferentes não contam de novo. Dividido pela `CARTEIRA`.
- **Positivação do dia:** clientes positivados pela primeira vez no mês naquele dia (na pasta ou no total).
- **Dias de venda:** segunda a sábado (sábado é dia de venda até meio-dia); domingo não tem meta e os feriados ligados no calendário (fase 13) também não contam como dia de venda. A meta do dia é a meta do mês dividida pelos dias de venda do mês.
- **Esperado até hoje:** a parte do mês já passada em dias de venda, até o último dia com venda. Ex.: 15 de 26 dias = 58%.
- **Fornecedores das pastas:** tudo o que saiu dos fornecedores de cada pasta, vendido por **qualquer** equipe (outras pastas e Televendas incluídos), dividido pela soma das metas desses fornecedores. O total dessa tela soma os fornecedores com meta. Só financeiro: a meta de positivação por fornecedor ainda não existe. Fornecedor sem pasta ou sem meta fica fora dessa tela.
- **Total (T):** é a Polybalas inteira (a linha `PLB`, o "PB" do painel do Excel).
- **Produtos foco:** `META` é a meta de positivação (clientes distintos que compraram algum produto do foco, `ID PRODUTO` → `PRODUTO FOCO`) e `META II` é a meta financeira (soma de `VALOR` dos produtos do foco). Foco sem `META II` mostra só a positivação.

### As cores (sempre junto da porcentagem escrita)

| Cor | Faixa |
|---|---|
| Verde | 100% ou mais |
| Amarelo | 80 a 99% |
| Laranja | 70 a 79% |
| Vermelho | abaixo de 70% |

- **No dia**, a faixa é o realizado sobre a meta do dia.
- **No mês e nos produtos foco**, a faixa é o **ritmo**: o realizado comparado com o esperado até hoje. Fazer 54% da meta quando o esperado era 59% dá 92% do ritmo, amarelo. Assim o meio do mês não fica todo vermelho só porque o mês não acabou.

## As telas da TV

| Tela | O que mostra | Entra na rotação quando |
|---|---|---|
| **Metas do mês** | Evolução do financeiro total: cada barra é quanto aquele dia fez da meta do dia, e a linha é o mês acumulado comparado ao esperado até o dia (100% = no ritmo de fechar a meta), com o "mês X%" já feito na ponta. Depois, um cartão por pasta, de financeiro e de positivações, com a marca do esperado. | Totais, fornecedores e vendas lidas |
| **Metas do dia** | Barras de financeiro e positivações do último dia com venda, por pasta, com a linha dos 100%. | as mesmas, e o último dia com venda não é domingo |
| **Fornecedores** ("Fornecedores das pastas") | Uma barra por pasta e o total, com tudo o que saiu dos fornecedores da pasta (de qualquer equipe): à esquerda o financeiro do mês (cor = ritmo, com a marca do esperado), à direita o do dia. | fornecedores, metas por fornecedor e vendas lidas |
| **Televendas por pasta** | O Televendas inteiro (TLV) e, por pasta, o que ele vendeu dos fornecedores dela: financeiro e positivação, no mês (cor = ritmo, com o esperado) e no dia. | Totais (com a linha TLV), fornecedores e vendas lidas |
| **Televendas × pastas** | As pastas e o TLV ordenados pela positivação do mês (o TLV destacado), o financeiro na mesma ordem, o total, e duas roscas: a parte dos clientes positivados e do financeiro da Polybalas que passou pelo Televendas. | as mesmas |
| **Televendas em destaque** | Frases curtas com um número grande, uma de cada vez. | as mesmas |
| **E-commerces** | A parte de cada canal (site, Reppos, Yalo, ION, Televendas e digitados) nas vendas do mês, do dia e nos clientes do mês; ao lado, quanto das vendas de cada pasta entrou pelos e-commerces, com a cor de cada um; embaixo, a evolução do mês, dia a dia. | 335 e vendas lidas (com `NUMERO PEDIDO`) e alguma venda por e-commerce no mês |
| **E-commerce em destaque** | Frases curtas com um número grande, uma de cada vez. | as mesmas |
| **Produtos foco** | Para cada produto foco, uma barra de positivação (META) e uma de financeiro (META II), do melhor para o pior, com o esperado. Se não couber, passa as páginas com fade. | produtos foco, metas dos produtos foco e vendas lidas |

Todas mostram "atualizado às HH:MM" (pela data do arquivo) e o aviso **Dados desatualizados** quando a planilha não muda há mais horas do que o limite de Configurações (padrão 24).

**Toda tela é uma opção.** Fora o Quadro, cada tela é ligada ou desligada em **Configurações → TV e avisos** (modo Padrão) e em **Modos da TV** (cada modo com a sua escolha). Lá as telas aparecem em grupos (Equipe, Vendas, Televendas, E-commerces, Integrações), com uma frase sobre cada uma. Desligar não apaga nada.

**Arquivo ausente ou com erro:** só as telas que dependem dele saem da rotação; o motivo aparece na página Painéis e vai para o `hub.log`. Nada derruba a TV.

## Televendas na TV (fase 29)

Notei que o Televendas está muito ativo na positivação, então criei telas só para ele.

- **Região = pasta dos fornecedores.** O Televendas vende de todos os fornecedores; "o Televendas na pasta B" é tudo o que ele vendeu dos fornecedores da pasta B (planilha de fornecedores, `ID FORNECEDOR` → `PASTA`). Venda de fornecedor sem pasta conta só na linha TLV.
- **TLV** (primeira linha) é tudo o que o Televendas vendeu, contra a META e a CARTEIRA da linha TLV da planilha Totais: o mesmo número do cartão TLV em Metas do mês.
- **Positivação** é a contagem distinta de clientes em cada nível: o cliente que comprou pelo Televendas fornecedores das pastas A e B conta 1 na A, 1 na B e 1 no TLV.
- **Metas por pasta:** vêm da planilha opcional `(BASE) - Metas Polybalas - Televendas` (`PASTA`, `META`, `CARTEIRA`). Sem ela, o Hub estima, e a tela avisa "Metas por pasta estimadas":
  - financeiro: a META do TLV dividida pelo peso de cada pasta nas metas dos fornecedores (ou na META da pasta, se não houver metas por fornecedor);
  - positivação: a CARTEIRA de cada pasta vezes a parte da carteira da Polybalas que é do Televendas (CARTEIRA do TLV ÷ CARTEIRA do PLB). Não dá para só dividir a carteira do TLV, porque o mesmo cliente conta em cada pasta de que comprou.
- **Dia e cores:** como nas outras telas. No mês, a cor é o ritmo (realizado contra o esperado até hoje); no dia, o realizado contra a meta do dia (meta do mês ÷ dias de venda).
- **Participação** (as roscas): clientes positivados pelo Televendas ÷ todos os clientes positivados no mês, e financeiro do Televendas ÷ financeiro de tudo. Só a porcentagem vai para a TV.
- **Frases:** o Hub monta as frases com as porcentagens que já calculou (ritmo do mês, participação, meta do dia, melhor pasta, maior oportunidade, pastas no ritmo, posição entre as equipes e a distância para a Polybalas). Nada sai do PC da sala e nada depende de internet.

## E-commerces na TV (fase 31)

Eu queria ver como estão as vendas nos e-commerces da Polybalas: o site (polybalas.com.br), a Reppos e a Yalo (Nova Liz, o e-commerce da Mondelez).

- **De onde vem o canal:** da 335. O sistema grava o emitente de cada pedido: `E-COMMERCE POLYBALAS` é o site, `ECOM REPPOS` a Reppos, `YALO - NOVA LIZ` a Yalo e `FORCA DE VENDAS` o ION, o app dos vendedores (não é e-commerce). Qualquer outro emitente é uma pessoa que digitou o pedido: se o vendedor do pedido na 8081 é do Televendas, o canal é **Televendas**; se não, **Digitados** (brindes e outros). O Hub lê só o número do pedido e o emitente, decide o canal na hora e não guarda o nome de quem digitou.
- **Ligação com a 8081:** pelo `NUMERO PEDIDO`. Valor, cliente, pasta e fornecedor saem da 8081, como nas outras telas. Um pedido da 8081 que não está na 335 conta como **Fora da 335**, e a página Painéis avisa quantas linhas foram assim (sinal de que a 335 não cobre o mês todo). Pedido que só está na 335 (por exemplo, posição P, pendente) não conta.
- **Parte no financeiro:** valor do canal ÷ valor de tudo no mês (ou no último dia com venda).
- **Clientes:** contagem distinta de cliente, como a positivação. Quem comprou pelo site e pelo ION conta nos dois, então as partes de clientes não somam 100%.
- **Pasta:** a do vendedor do pedido na 8081. O pedido que o cliente faz no e-commerce fica com o vendedor dele, então dá para ver quais pastas mais vendem por e-commerce.
- **Nem todo e-commerce atende todas as pastas.** Hoje, o site atende todas, a Reppos só a B e a F, e a Yalo só a C. Como isso pode mudar, o Hub não fixa essa lista: o e-commerce aparece na pasta quando vendeu nela no mês (sem venda, fica "—"). Para comparar as pastas de igual para igual, a TV mostra ao lado de cada barra a parte do **site**, e as frases comparam as pastas pelo site; a Reppos e a Yalo ganham frases próprias com o peso delas nas pastas que atendem.
- **Sem meta:** ainda não há meta para o e-commerce, então as barras não têm cor de faixa; cada e-commerce tem uma cor própria (site azul, Reppos laranja, Yalo lilás), sempre com o nome ou a legenda ao lado.
- **Frases:** parte do mês que entrou pelos e-commerces, quantos clientes compraram por eles, o e-commerce que mais vende, quantos clientes do e-commerce só compraram por ele, a pasta que mais vende pelo site, onde a Reppos e a Yalo vendem e quanto pesam lá, o pedido médio do e-commerce comparado ao do ION e a parte do dia.
- **No app**, a página **E-commerces** (menu Dados) mostra os valores: financeiro, pedidos, pedido médio e clientes por canal, a tabela por pasta, os fornecedores que mais vendem pelos e-commerces e o dia a dia. A TV continua só com porcentagens.

## Leitura com cache

O Hub só relê um arquivo quando a data de modificação ou o tamanho mudam. A leitura roda em segundo plano: enquanto um arquivo grande é lido, a TV continua com os dados anteriores.

## Regras de negócio que defini (20/10/2026)

- Positivação é o atendimento único do mês, contado com contagem distinta de cliente.
- Todas as posições de pedido contam; cancelado não vem na extração.
- Sábado é dia de venda (até meio-dia).
- `META` dos produtos foco é positivação e `META II` é financeiro.
- "PB" é a Polybalas, ou seja, o total.
- Positivação é cliente único na pasta e no total, sem acumular ("positivação é diferente de atendimento").
- Cor de cada pasta é o padrão da empresa: A vermelho, B rosa (#FE017E), C roxo, D azul claro, E verde escuro, F azul escuro; G (Canal Farma) sem cor própria.

- As metas da pasta e do total vêm da planilha Totais (`META` e `CARTEIRA`); a planilha antiga de metas por vendedor saiu. A meta por fornecedor é usada na tela Fornecedores das pastas.

- TLV é o Televendas: vendedores "P-TLV-" do supervisor Televendas, que vendem de todos os fornecedores.
- A pasta conta só o que os colaboradores dela vendem; o total dos fornecedores conta tudo, venha de onde vier. Para o gerente de pasta conta tudo (é a tela **Fornecedores das pastas**, nome escolhido para não falar em "visão do gerente").
- O gráfico de evolução mostra o dia a dia e também como está o total do mês.
