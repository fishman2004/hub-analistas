# Hub com IA: a demonstração

Montei uma versão de demonstração do Hub com IA para apresentar a quem possa investir. Ela roda com uma empresa **fictícia**, a **Distribuidora Exemplo**, e nunca usa dados da Polybalas.

## Como abrir

1. Rode `instalar.bat` uma vez (ele instala também a biblioteca da IA).
2. Dê dois cliques em **`demo.bat`**.
3. A TV abre em `http://127.0.0.1:8899/tv`. O app fica em `http://127.0.0.1:8899`: entre como **Ana Souza**, PIN **1234**, e abra **Dados → Hub com IA**.

A demonstração usa outra pasta de dados (`%LOCALAPPDATA%\Hub-demo`) e outra porta (8899). Dá para abrir junto com o Hub de verdade, sem mexer nele. Para começar do zero, feche o Hub da demonstração e apague a pasta `Hub-demo`.

## A chave da IA

Na página **Hub com IA**, em **Chave da IA**, cole a chave e clique em **Salvar e testar**. O Hub faz uma chamada mínima e diz se a chave funcionou ou por que foi recusada (vencida, sem internet, limite de uso).

- A chave fica só no PC, no arquivo `chave-ia.txt` dentro de `%LOCALAPPDATA%\Hub-demo`. Também vale a variável `ANTHROPIC_API_KEY`.
- Ela nunca vai para o GitHub, para a TV ou para o celular. Na página aparecem só o começo e o fim dela.
- Sem chave, ou se a chamada falhar, tudo continua funcionando com **frases prontas do Hub**, feitas com os mesmos números. A página avisa o motivo. Assim a apresentação não trava.
- Salvar a chave em branco apaga o arquivo.

## Quanto a IA está sendo usada

Em **Configurações → Uso da IA** (só administradores, e só no modo demonstração) aparecem as chamadas de hoje e do mês, quantas falharam, os tokens e o **custo estimado em dólar**, mais os últimos dias com uso e o que foi cada chamada (análise automática, pergunta ou teste da chave). As frases prontas do Hub, sem IA, não contam. O valor oficial continua em platform.claude.com, em **Usage**.

## O que ela mostra

| Parte | Onde | O que faz |
|---|---|---|
| **Destaque do dia** | TV (tela nova na rotação) | De 5 a 6 frases curtas sobre o dia, com %, incluindo o Televendas comparado às pastas |
| **Análise automática** | Hub com IA | A cada atualização das planilhas, a IA lê o resumo e aponta o que chama atenção e onde agir |
| **Pergunte ao Hub** | Hub com IA | Perguntas em português sobre os números ("Como o Televendas está comparado às pastas?") |
| **Boletim do dia** | Hub com IA | Prévia, em balões de WhatsApp, do texto que o Pombo mandaria para cada equipe |
| **Avançar o dia** | Hub com IA | Grava a 8081 fictícia com mais um dia de vendas: os painéis, os destaques e a análise se refazem sozinhos |

## Roteiro de 10 minutos

1. O problema: hoje os números chegam em planilha e alguém precisa interpretar.
2. A TV da sala com os painéis e o Destaque do dia.
3. **Avançar o dia** e mostrar as barras e as frases mudando.
4. Uma pergunta ao vivo no **Pergunte ao Hub**, de preferência sugerida pela plateia.
5. O boletim que cada supervisor receberia no WhatsApp.
6. O custo por mês e o que precisaria para levar a outras filiais ou empresas.

## O que vai para a IA

Só um **resumo em porcentagens**: financeiro e positivação do mês e do dia por pasta, Televendas e total, o % esperado até o dia, os fornecedores por pasta e os produtos foco. Nada de nomes de clientes, vendedores ou valores em reais. O modelo é o Claude Opus 5.5, com esforço baixo; cada análise custa alguns centavos de dólar.

Por enquanto a IA **só liga no modo demonstração**. Usar com os dados reais da empresa depende da minha aprovação e da do gestor, e mesmo assim só com porcentagens.
