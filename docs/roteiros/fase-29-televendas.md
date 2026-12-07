# Roteiro de teste · Fase 29 · Televendas na TV

Leva uns 10 minutos, com a TV da sala ligada e as planilhas dos painéis na pasta. Esta fase não muda o banco.

## Antes de começar
- Extraia o ZIP por cima, rode `instalar.bat` e reinicie o PC da sala, como sempre.
- A planilha **Totais** precisa ter a linha **TLV** (META e CARTEIRA do Televendas). Sem ela, as 3 telas novas ficam fora da rotação.

## Passos
1. Em **Painéis**, a lista mostra a planilha nova **Metas do Televendas por pasta** como opcional ("as metas do Televendas em cada pasta são estimadas...").
2. Na TV, aparecem 3 telas novas no rodízio (no modo Padrão): **Televendas por pasta**, **Televendas × pastas** e **Televendas em destaque**. Se não aparecerem, confira o modo da TV em **TV da sala** e ligue as telas em **Modos da TV**.
3. **Televendas por pasta**: a primeira linha (TLV) é o Televendas inteiro; depois, uma linha por pasta com o que ele vendeu dos fornecedores dela. Quatro barras por linha: financeiro do mês, financeiro do dia, positivação do mês e positivação do dia. No mês, a cor é o ritmo e o traço branco é o esperado até hoje. Embaixo aparece "Metas por pasta estimadas" enquanto a planilha do Televendas não estiver na pasta.
4. Confira a linha **TLV** com a planilha do Excel: a positivação do mês deve bater com a da tela **Metas do mês** (cartão TLV).
5. **Televendas × pastas**: as equipes (pastas e TLV) ordenadas pela positivação do mês, com o TLV destacado em azul, o financeiro na mesma ordem e o total embaixo. À direita, duas roscas: quantos % dos clientes positivados da Polybalas compraram pelo Televendas e quantos % do financeiro saíram dele.
6. **Televendas em destaque**: uma frase de cada vez, com o número grande, trocando sozinha (as frases dividem o tempo da tela). Na TV pausada, as setas ↑ ↓ passam as frases; no PDF, cada frase vira uma folha.
7. Nenhuma tela mostra valor em reais, quantidade de clientes ou nome: só porcentagens, letras das pastas e posições ("1º lugar").
8. Coloque na pasta dos painéis um arquivo `(BASE) - Metas Polybalas - Televendas.xlsx` com as colunas `PASTA`, `META` e `CARTEIRA` (uma linha por pasta). Em poucos segundos o aviso "estimadas" some e as barras usam essas metas.
