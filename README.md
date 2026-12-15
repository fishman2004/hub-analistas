<p align="center">
  <img src="hub/web/static/hub.svg" width="72" alt="">
</p>

<h1 align="center">Hub dos Analistas</h1>

<p align="center"><strong>Quem está na sala e o que cada um está fazendo, na TV, de relance.</strong><br>
Presença da equipe e quadro de demandas (A fazer · Fazendo · Concluído hoje), lançado por cada analista no próprio PC.</p>

<p align="center">
  <img src="https://img.shields.io/badge/vers%C3%A3o-1.30.0-2f6f9f" alt="Versão 1.30.0">
  <img src="https://img.shields.io/badge/python-3.12%2B-3776AB?logo=python&logoColor=white" alt="Python 3.12+">
  <img src="https://img.shields.io/badge/Windows-sem%20administrador-0078D4" alt="Windows, sem administrador">
  <a href="LICENSE"><img src="https://img.shields.io/badge/licen%C3%A7a-MIT-2e8b57" alt="Licença MIT"></a>
</p>

<p align="center">
  <img src="docs/imagens/tv.jpg" width="820" alt="Tela da TV: faixa de presença no topo e três colunas de demandas com a cor de cada analista">
</p>

> **Estado:** finalizado e em uso na sala. Novas versões saem quando houver necessidade.

---

## O problema

Numa sala de analistas, ninguém sabe de relance quem está onde nem o que cada um está fazendo. Quem chega (o gerente, outro setor) precisa perguntar. As demandas ficam espalhadas entre e-mails, mensagens e a cabeça de cada um.

## A solução

Uma **TV na sala**, ligada num PC sempre ligado, mostra:

- **Presença:** Na sala, Em reunião, Pausa ou Fora da empresa, e **desde quando**. Cada pessoa marca a própria presença com um toque; nada é detectado automaticamente.
- **Quadro da equipe:** A fazer → Fazendo → Concluído hoje, com a cor e as iniciais de cada analista, as atrasadas em destaque e o prazo de cada demanda.
- **Demanda reservada:** um assunto sensível aparece só como "Demanda reservada". O título nunca sai do servidor para a TV, e no app só o dono, quem criou, o gestor e os administradores o veem.
- **Visão do gestor:** o dia da equipe numa tela só (presença, a fazer, fazendo, concluídas hoje e atrasadas por pessoa) e todas as demandas com filtros.
- **Banco de horas** (só no app, nunca na TV): o gestor importa o saldo que o RH envia e cada analista lança a entrada e a saída do dia, vendo na hora se está com horas extras ou negativas. Só a própria pessoa e o gestor veem.
- **Rotinas com horário:** PHD, transferências de pedidos, atualizações de positivações e comparativo de rotas ficam cadastrados na página **Rotinas**. No horário, o cartão aparece sozinho em A fazer do responsável e a TV toca um aviso com uma faixa na tela (a página Rotinas mostra os avisos de hoje e tem o botão **Testar aviso na TV agora**); depois do prazo ("até HH:MM"), ele fica atrasado. Nas transferências, cada pasta marca a sua e a rotina conclui sozinha quando todas marcarem; a atualização seguinte só libera depois disso.
- **Prioridades do mês:** a lista do início do mês (lançar a meta, confirmar a meta com o gerente, comissões até o dia 10, campanhas até o dia 15 e o que mais a equipe acrescentar). Fica na TV até tudo estar feito, com quem fez cada item; o que passou do prazo aparece como atrasado.
- **Envios do dia:** os relatórios que o [Pombo](https://github.com/fishman2004/pombo) de cada analista mandou hoje, lidos do histórico dele na pasta de rede: horário, envio, quem, canal e se saiu tudo (✓), se teve falha (⚠) ou se ainda está em andamento (⏳).

Cada analista usa o **app** pelo navegador do próprio PC, sem instalar nada. Também dá para usar no **celular**, pela Wi-Fi da empresa (página **No celular**, com QR Code e atalho na tela inicial). Entra digitando o próprio nome e um **PIN** de 4 a 6 números (quem ainda não tem cadastro pede pela própria tela, e um administrador aprova), marca a presença, lança demandas e as move entre as colunas. Em **Prioridades**, cria a lista do mês com um clique ("Criar lista padrão do mês"), acrescenta itens (com pasta e prazo, se quiser) e marca o que já foi feito. O botão **Tema** no cabeçalho alterna entre automático (segue o Windows), claro e escuro, e cada navegador lembra a sua escolha. Tudo fica no **histórico**, com quem fez e quando.

<p align="center">
  <img src="docs/imagens/app.jpg" width="680" alt="App do analista: botões de presença e o quadro com as próprias demandas">
</p>

## Como funciona

```mermaid
flowchart LR
    subgraph PCs dos analistas
        A[App no navegador]
    end
    subgraph PC reserva da sala
        S[Servidor do Hub<br>Python + SQLite]
        T[Navegador em tela cheia]
    end
    A -- rede da empresa --> S
    S -- a cada 5 s --> T
    T --> TV[(TV da sala)]
```

- **Regras do dia calculadas, não agendadas:** "Concluído hoje", "Fora da empresa" depois da meia-noite, "atrasada" e o cartão de cada rotina no horário dela são calculados toda vez. Não há tarefa agendada que possa falhar.
- **A TV passa de uma tela para a outra sozinha:** o Quadro, a tela **Prazos da semana** (quando há prazos), as **Prioridades do mês** (até tudo estar feito) e os **painéis de metas** (do mês, do dia e produtos foco), que o Hub calcula das planilhas de vendas guardadas na pasta dos painéis e mostra **só em porcentagem** ([paineis.md](docs/paineis.md)), e os **Envios do dia** do Pombo. Os tempos ficam em **Configurações**. Se houver demanda atrasada, um aviso fica no topo em todas as telas.
- **Descrição e arquivos nas demandas:** cada demanda tem um campo **Descrição** (para pedidos extensos; no quadro, o cartão mostra "📝 Descrição" e um clique abre o texto) e aceita arquivos (Excel, PDF...). Para mexer num arquivo, baixe, edite e use **Enviar nova versão**. A página **Demandas** acha qualquer demanda, inclusive as concluídas há tempo. Nada disso aparece na TV.
- **Calendário:** a página **Calendário** junta compromissos, feriados, ausências, prazos das demandas e das prioridades e rotinas. Os feriados saem da meta do dia dos painéis, das rotinas e do banco de horas. Na TV, a tela **Agenda** mostra hoje e os próximos dias.
- **Rotinas do mês:** o calendário de rotinas do gestor (categorias com cor e regras por dia útil), no **Calendário → Rotinas do mês**, com "feita" no dia. Na TV, o mês inteiro e depois um zoom no dia de hoje.
- **Trilha do dia:** os horários de cada analista em blocos com ícone. Cada bloco acende verde quando é feito no horário, âmbar quando é feito depois e vermelho quando o horário passa sem marcar. No Quadro, "Minha trilha de hoje"; na TV, a luz passando pela trilha de cada um.
- **Justificativas:** nas rotinas do mês e na trilha, um texto curto para explicar o que não deu no dia (ou deu depois).
- **Movimento e atalhos:** menu em grupos, **Ctrl+K** para ir a qualquer página, avisos que somem sozinhos, quadro que mostra o que mudou e, na TV, telas que entram em cascata, barras que crescem e a demanda concluída comemorando.
- **Notas pessoais:** a página **Notas** é um bloco de notas só seu (nem o gestor vê), com arquivos, busca e "Transformar em demanda".
- **Modos da TV:** cada modo é uma receita da rotação (quais telas, ordem e tempos). **Início de mês** foca nas demandas e **Fim de mês** nos números, e os dois ligam sozinhos; há outros prontos (Reunião na sala sem som, Visita com os títulos escondidos...). Troque na página **TV da sala** e crie os seus em **Modos da TV**.
- **Prioridades por pasta e Assistente:** cada analista fica ligado às suas pastas (página **Pessoas**) e marca a prioridade do mês pasta por pasta; a página e a TV mostram quais pastas já concluíram e quais faltam. As **Metas do mês** ficam à parte, numa tabela com as etapas (enviar ao gerente, ajustes, devolução e upload) nas linhas e as pastas nas colunas. O papel **Assistente** (jovem aprendiz de meio período) pega demandas, tem jornada própria no banco de horas e não entra nas prioridades.
- **Exportar em PDF:** na página **TV da sala**, qualquer tela (ou todas) sai num PDF igual à TV, para mandar a alguém, com a mesma regra da TV (painéis só em %).
- **Pausar a TV:** um clique (ou Espaço) na própria TV pausa na tela atual. Pelo app, a página **TV da sala** pausa a TV da sala numa tela, troca de tela e retoma, ou abre qualquer tela só no seu PC. A pausa volta sozinha depois de 15 minutos.
- **Tema de Natal:** de 1º de dezembro a 6 de janeiro (ou quando um administrador ligar), neve, luzinhas, Papai Noel passando, música de Natal na TV da sala e sinos nos avisos.
- **A TV nunca rola:** uma coluna com mais demandas do que cabem passa as páginas sozinha, com um fade. Se o servidor cair, a TV mantém a última tela e avisa "sem atualização desde HH:MM".
- Detalhes em [docs/arquitetura.md](docs/arquitetura.md).

## Instalação (PC reserva, sem administrador)

1. Python 3.12+ "só para mim" ([passo a passo](docs/instalacao.md)).
2. Baixe o projeto (**Code › Download ZIP**) e extraia numa pasta fixa.
3. Dois cliques em **`Instalar.exe`** ([e se o Windows avisar ou a empresa bloquear?](docs/instalacao.md#os-arquivos-da-pasta)). Ele também faz o Hub abrir junto com o Windows e cria o atalho **Hub dos Analistas**, com ícone, na Área de Trabalho.
4. Dois cliques no atalho (ou em **`Hub.exe`**). A TV abre em tela cheia. Se ela não tocar o aviso das rotinas, [libere o som no Edge](docs/roteiros/fase-7-rotinas.md#som-na-tv).
5. Em outro PC, abra `http://NOME-DO-PC-RESERVA:8800` e clique em **Criar o primeiro administrador**. Depois, cada pessoa pede o cadastro na tela Entrar e você aprova em **Pessoas** (ou cadastra a equipe direto em **Pessoas**).
6. Usa o Pombo? Em **Configurações → Pombo**, informe a pasta do histórico (a mesma escolhida no Pombo de cada analista, em Configurações › Pasta do histórico). Os envios de hoje aparecem na página **Envios** e na TV.

Para tirar o Hub do PC, dois cliques em **`Desinstalar.exe`** (ele pergunta antes o que fazer com os dados: manter, guardar uma cópia na Área de Trabalho ou apagar). [Detalhes](docs/instalacao.md#desinstalar).

Primeira vez na empresa? Comece pelo [teste de rede](docs/primeiro-uso.md).

### Quer só ver funcionando?

```powershell
$env:HUB_DADOS = "$env:TEMP\hub-demo"
.venv\Scripts\python -m tools.seed_demo
.venv\Scripts\python -m hub
```

Cria uma equipe, demandas, rotinas, prioridades do mês, planilhas de vendas e um histórico do Pombo **fictícios** numa pasta separada (PIN de todos: `1234`). O script se recusa a escrever sobre uma equipe de verdade.

### Demonstração com Chave API IA

Dois cliques em **`Demo.exe`** abrem o Hub com a **Distribuidora Exemplo**, uma empresa fictícia, numa pasta e porta separadas (8899), com a tela **Destaque do dia**, a análise automática, o **Pergunte ao Hub** e a prévia do boletim. A Chave API IA fica só no PC. Detalhes em [docs/demo-ia.md](docs/demo-ia.md).

## Documentação

| Documento | Para quem |
|---|---|
| [Instalação](docs/instalacao.md) | Quem vai montar o PC da sala |
| [Primeiro uso](docs/primeiro-uso.md) | O roteiro na empresa, começando pelo teste de rede |
| [Arquitetura](docs/arquitetura.md) | Quem vai manter o código |
| [Segurança e dados](docs/seguranca-e-dados.md) | TI e gestão: o que fica onde e quem vê o quê |
| [Painéis de dados](docs/paineis.md) | Quem exporta as planilhas: nomes, colunas e como o Hub calcula |
| [PHD automático](docs/phd.md) | O PHD calculado da 8081, uma planilha por pasta, para o Pombo mandar no grupo |
| [Base 8081 do Google Drive](docs/drive-8081.md) | Como o Hub baixa sozinho a 8081 que a automação salva no Drive (a ponte com chave) |
| [Hub com Chave API IA (demonstração)](docs/demo-ia.md) | Quem vai apresentar: como abrir, a chave, o roteiro e o que vai para a API de IA |
| [Limitações](docs/limitacoes.md) | Todos |
| [Roadmap](docs/roadmap.md) | As 31 fases já entregues e as ideias para depois |
| [Plano da v3](docs/plano-v3.md) | As sugestões do gestor: pausa da TV, anexos, notas, calendário, modos da TV e PDF |
| [Plano da v5](docs/plano-v5.md) | Rotinas do mês, trilha do dia, animações e a 8081 do Google Drive |
| [Roteiros de teste](docs/roteiros/) | Como conferir cada fase, passo a passo |
| [Decisões técnicas](docs/decisoes.md) | Por que cada escolha foi feita |

## Para desenvolvedores

```bat
.venv\Scripts\python -m pip install -r requirements-dev.txt
.venv\Scripts\python -m pytest
```

Python 3.12+ · FastAPI · Jinja2 · SQLite (WAL) · JavaScript puro na TV · pytest, com mais de 480 testes automáticos. O design e o plano de construção da v1 estão em [docs/v1-design.md](docs/v1-design.md) e [docs/v1-plano.md](docs/v1-plano.md).

## Projetos irmãos

- [Pombo](https://github.com/fishman2004/pombo), que envia os relatórios por e-mail e WhatsApp. O Hub lê o histórico dele para a tela Envios do dia ([como](docs/arquitetura.md#envios-do-pombo-fase-9)).
- [AtualizaPF](https://github.com/fishman2004/Atualiza_PF): atualiza as planilhas do Excel no horário.

## Licença

[MIT](LICENSE) © 2026 Kayo Ibiapino. Você pode usar, adaptar e distribuir, inclusive na empresa, desde que mantenha o aviso de direitos autorais e a licença.

## Autor

Criado por **Kayo Ibiapino**, analista de dados e desenvolvedor.

[GitHub](https://github.com/fishman2004) · [LinkedIn](https://www.linkedin.com/in/kayo-ibiapino-584756275/) · [krli_1@proton.me](mailto:krli_1@proton.me)
