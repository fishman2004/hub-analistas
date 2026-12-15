# Instalação no PC reserva

## 1. Python "só para mim"

1. Baixe o Python 3.12 ou mais novo em [python.org/downloads](https://www.python.org/downloads/).
2. No instalador: **desmarque** "Use admin privileges when installing py.exe", **marque** "Add python.exe to PATH" e clique em **Install Now**.

## 2. Baixar e instalar

1. No GitHub: **Code › Download ZIP**. Extraia numa pasta fixa, por exemplo `Documentos\Hub`.
2. Dois cliques em **`Instalar.exe`**: cria o ambiente, baixa as bibliotecas, faz o Hub **abrir junto com o Windows** e cria o atalho **Hub dos Analistas**, com ícone, na Área de Trabalho. Se a empresa bloquear a criação do atalho, o instalador avisa e o `Hub.exe` continua valendo.

## Os arquivos da pasta

| Arquivo | O que faz |
|---|---|
| `Hub.exe` | Abre o Hub e a TV. Na primeira vez, oferece a instalação |
| `Instalar.exe` | Instala ou atualiza |
| `Demo.exe` | Abre a demonstração, com dados fictícios |
| `Desinstalar.exe` | Remove o programa e pergunta o que fazer com os dados |

Os `.exe` são lançadores pequenos, só para ter ícone: eles abrem os scripts da pasta `scripts`. O código deles está em `tools/lancador`.

Eles não têm assinatura digital, então o Windows pode mostrar "O Windows protegeu o computador" na primeira vez. Se você baixou deste repositório, clique em **Mais informações › Executar assim mesmo**. Se a empresa bloquear arquivos `.exe`, dê dois cliques no arquivo de mesmo papel em `scripts` (`instalar.bat`, `iniciar.bat`, `demo.bat` ou `desinstalar.bat`): o resultado é igual.

## 3. Abrir

Dois cliques no atalho **Hub dos Analistas** (ou em **`Hub.exe`**). O servidor sobe sem janela, e a TV abre no Edge em **tela cheia (modo quiosque)**.

- Para sair do modo quiosque: **Alt+F4**.
- Abrir de novo não cria outra cópia: só reabre a TV.
- A TV toca um aviso no horário de cada rotina. Se ela não tocar, libere o som do site uma vez no Edge ([passo a passo](roteiros/fase-7-rotinas.md#som-na-tv)) e confira se o som do PC sai pela TV.

## 4. Primeira configuração

1. De qualquer PC da sala, abra `http://NOME-DO-PC-RESERVA:8800`. O nome do PC aparece no teste de rede ([primeiro-uso.md](primeiro-uso.md)).
2. Clique em **Criar o primeiro administrador**, digite o seu nome e crie o seu PIN: você entra já como administrador. Depois, cadastre a equipe em **Pessoas** (iniciais e cor são escolhidas sozinhas e podem ser trocadas) ou deixe cada um pedir o cadastro na tela Entrar.
3. Cada analista abre o mesmo endereço no próprio PC, digita o próprio nome, cria o PIN e salva o endereço nos favoritos. Quem não foi cadastrado clica em **Ainda não tenho cadastro** e um administrador aprova em **Pessoas**.

## Desligar o "abrir com o Windows"

Apague o arquivo `Hub.cmd` em `%APPDATA%\Microsoft\Windows\Start Menu\Programs\Startup`.

## Onde ficam os dados

`%LOCALAPPDATA%\Hub`: `hub.db` (o banco), `copias\` (as cópias diárias dos últimos 14 dias) e `hub.log`.
Para restaurar uma cópia:

1. Feche o Hub. Ele roda sem janela: no **Gerenciador de Tarefas**, encerre o processo **pythonw.exe** do Hub.
2. Em `%LOCALAPPDATA%\Hub`, **apague `hub.db-wal` e `hub.db-shm`**, se existirem. Sem isso, o SQLite reaplica alterações antigas por cima da cópia restaurada e pode estragar o banco.
3. Copie `copias\hub-AAAA-MM-DD.db` por cima de `hub.db` e abra o Hub de novo (`Hub.exe`).

## Atualizar para uma versão nova

Extraia o ZIP novo por cima da pasta e rode `Instalar.exe` de novo. Os dados ficam em `%LOCALAPPDATA%\Hub` e não são apagados.

Não precisa fechar nada antes. Desde a 1.25.1, o Hub aberto confere a cada 20 segundos se os arquivos foram trocados; quando vê uma versão nova, ele se fecha e abre a nova sozinho, e a TV que já está aberta continua (fica uns segundos sem atualizar). O motivo do registro aparece no `hub.log`, em `%LOCALAPPDATA%\Hub`.

Se o Hub aberto for anterior à 1.25.1, ele ainda não sabe fazer isso: dou dois cliques em `Hub.exe` (desde a 1.21.1 ele fecha a versão antiga e abre a nova) ou fecho o **pythonw.exe** no Gerenciador de Tarefas. Sem isso, o Hub antigo continua no ar servindo as páginas novas e a tela Entrar dá "Internal Server Error" nos outros PCs.

## Desinstalar

Dois cliques em **`Desinstalar.exe`**, na pasta do Hub. Não precisa de administrador. Ele:

1. Pede confirmação (**S** para continuar, **N** para sair sem mexer em nada).
2. Fecha o Hub, se estiver aberto (o servidor sem janela).
3. Mostra onde estão os dados e pergunta o que fazer com eles:
   - **1 · Manter** (recomendado): os dados ficam em `%LOCALAPPDATA%\Hub`. Se instalar de novo, volta tudo como estava.
   - **2 · Guardar uma cópia e apagar**: grava `Hub - copia AAAA-MM-DD HHMM.zip` na Área de Trabalho (o banco inteiro, as cópias diárias, os anexos, as planilhas e o log) e só então apaga os dados. Se a cópia falhar, os dados não são apagados.
   - **3 · Apagar sem cópia**: só depois de digitar `APAGAR`. Não tem volta.
4. Tira o Hub do "abrir junto com o Windows" (apaga o `Hub.cmd` da pasta Inicializar) e remove o atalho da Área de Trabalho.
5. Apaga os arquivos do programa (a pasta `.venv` e os arquivos que vieram no ZIP) e, por último, o próprio `Desinstalar.exe`. A pasta só some se ficar vazia: nada que você colocou nela é apagado.

Pastas que um administrador escolheu em **Configurações** fora de `%LOCALAPPDATA%\Hub` (planilhas dos painéis, anexos ou PHD numa pasta da rede, por exemplo) **nunca são apagadas**: o desinstalador só mostra quais são. O Python e o Pombo também ficam. Se a TV continuar aberta no Edge, feche com **Alt+F4**.

**Para voltar a usar a cópia:** instale o Hub de novo, feche-o (Gerenciador de Tarefas, processo **pythonw.exe**), apague `hub.db-wal` e `hub.db-shm` em `%LOCALAPPDATA%\Hub`, extraia o `.zip` lá dentro (substituindo os arquivos) e abra com `Hub.exe`.
