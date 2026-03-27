# 📋 CAPS AD — Sistema de Fichas Inteligentes

> Sistema de gerenciamento de fichas de pacientes do **CAPS AD Teresina**, desenvolvido como aplicação desktop offline com interface web integrada.

---

## Índice

1. [Visão Geral](#visão-geral)
2. [Arquitetura do Sistema](#arquitetura-do-sistema)
3. [Estrutura de Arquivos](#estrutura-de-arquivos)
4. [Requisitos](#requisitos)
5. [Dependências — requirements.txt](#dependências--requirementstxt)
6. [Instalação e Compilação](#instalação-e-compilação)
7. [Primeiro Acesso](#primeiro-acesso)
8. [Funcionalidades](#funcionalidades)
9. [Funcionalidades](#funcionalidades)
10. [Segurança](#segurança)
11. [API — Endpoints](#api--endpoints)
12. [Banco de Dados](#banco-de-dados)
13. [Acesso em Rede Local](#acesso-em-rede-local)
14. [Manutenção e Backup](#manutenção-e-backup)
15. [Solução de Problemas](#solução-de-problemas)

---

## Visão Geral

O **CAPS AD** é uma aplicação desktop **Windows** que roda um servidor web local ([Flask](https://flask.palletsprojects.com/)) e abre automaticamente o navegador padrão do computador para exibir a interface de gerenciamento de fichas de pacientes.

**Características principais:**

- Funciona **100% offline** — não precisa de internet após a instalação
- Interface moderna e responsiva acessível via navegador
- Banco de dados local **SQLite** — dados ficam no próprio computador
- Pode ser acessado por outros dispositivos da **mesma rede Wi-Fi/LAN** (celulares, tablets, outros PCs)
- Sistema de **login com múltiplos usuários** e controle de perfis (admin / operador)
- **Sem dependências externas** após a compilação — apenas um `.exe`

---

## Arquitetura do Sistema

```
┌─────────────────────────────────────────────────┐
│              CAPS AD.exe (PyInstaller)           │
│                                                 │
│  ┌──────────────┐    ┌────────────────────────┐ │
│  │   app.py     │───▶│   Flask Web Server     │ │
│  │  (backend)   │    │   porta 5000           │ │
│  └──────────────┘    └────────────┬───────────┘ │
│                                   │             │
│  ┌──────────────┐    ┌────────────▼───────────┐ │
│  │  banco_dados │◀──▶│  SQLite Database       │ │
│  │    .db       │    │  (fichas + usuários)   │ │
│  └──────────────┘    └────────────────────────┘ │
└─────────────────────────────────────────────────┘
             │
             │ http://127.0.0.1:5000
             ▼
┌─────────────────────────────┐
│      Navegador Web          │
│  (Chrome, Edge, Firefox...) │
│                             │
│  login.html → index.html    │
└─────────────────────────────┘
```

**Fluxo de funcionamento:**

1. O usuário clica duas vezes no atalho da Área de Trabalho
2. O `.exe` inicia o servidor Flask na porta `5000`
3. Após 1,5 segundos, o navegador padrão abre automaticamente em `http://127.0.0.1:5000`
4. O usuário faz login → é redirecionado para o sistema principal
5. Os dados são lidos/gravados no banco SQLite local

---

## Estrutura de Arquivos

### Arquivos do Projeto (pré-compilação)

```
CAPS AD/
├── app.py              ← Backend principal (Python + Flask)
├── index.html          ← Interface principal do sistema
├── login.html          ← Tela de login
├── CAPS_AD.spec        ← Configuração do PyInstaller
├── build.bat           ← Script de compilação (execute este)
├── requirements.txt    ← Dependências Python do projeto
├── icone.ico           ← Ícone do executável e atalho
└── assets/             ← Arquivos estáticos da interface (CSS e JS)
    ├── style.css       ← Estilos globais da interface
    ├── app.js          ← Lógica e interatividade do frontend
    └── ...             ← Demais arquivos CSS e JS
```

> **Sobre a pasta `assets/`:** ela contém os arquivos CSS e JavaScript que compõem o frontend do sistema. Esses arquivos são empacotados junto ao executável pelo PyInstaller e servidos pelo Flask em tempo de execução. Ao adicionar novos arquivos na pasta `assets/`, certifique-se de referenciá-la no `CAPS_AD.spec` dentro da lista `datas` para que sejam incluídos na compilação:
>
> ```python
> datas = [
>     ('index.html',  '.'),
>     ('login.html',  '.'),
>     ('assets',      'assets'),   # ← inclui toda a pasta assets
>     ('static',      'static'),
> ]
> ```

### Arquivos gerados após compilação

```
CAPS AD/
└── dist/
    └── CAPS AD - Fichas Inteligentes.exe   ← Executável final
```

### Arquivos de dados criados em tempo de execução

```
%APPDATA%\CAPS_AD\               ← Pasta de dados (oculta no sistema)
├── banco_dados.db               ← Banco SQLite com fichas e usuários
└── .secret_key                  ← Chave de segurança das sessões
```

> **Importante:** `%APPDATA%` corresponde a `C:\Users\SeuUsuário\AppData\Roaming\` no Windows. Os dados do sistema ficam nessa pasta e **não** junto ao `.exe`.

---

## Requisitos

### Para compilar (desenvolvedores)

| Requisito            | Versão mínima | Observação                           |
| -------------------- | ------------- | ------------------------------------ |
| Windows              | 10 ou 11      | 64-bit recomendado                   |
| Python               | 3.8+          | Adicionar ao PATH durante instalação |
| pip                  | Qualquer      | Já incluso com Python                |
| Conexão com internet | —             | Apenas para baixar dependências      |

### Para usar o executável (usuários finais)

| Requisito                 | Observação                         |
| ------------------------- | ---------------------------------- |
| Windows 10 ou 11          | Nenhum outro software necessário   |
| Navegador web             | Chrome, Edge ou Firefox            |
| ~80 MB de espaço em disco | Para o executável e banco de dados |

---

## Dependências — requirements.txt

O arquivo `requirements.txt` lista todas as bibliotecas externas necessárias para compilar e executar o sistema em modo de desenvolvimento. Seu conteúdo é:

```
flask>=2.3.0
pyinstaller>=6.0.0
```

Para instalar todas as dependências de uma só vez, abra o Prompt de Comando na pasta do projeto e execute:

```bash
pip install -r requirements.txt
```

**Por que apenas duas dependências?**

O Flask já instala automaticamente suas sub-dependências (`werkzeug`, `jinja2`, `click`, `itsdangerous`). Tudo o mais que o `app.py` importa — `sqlite3`, `threading`, `hashlib`, `secrets`, `json`, `time`, `webbrowser`, `logging`, `platform`, `socket` — já faz parte da **biblioteca padrão do Python** e não precisa ser instalado.

| Pacote        | Finalidade                                         |
| ------------- | -------------------------------------------------- |
| `flask`       | Servidor web local que serve a interface e a API   |
| `pyinstaller` | Empacota tudo em um único `.exe` para distribuição |

---

## Instalação e Compilação

### Passo 1 — Instalar o Python

1. Acesse [https://python.org/downloads](https://python.org/downloads)
2. Baixe a versão mais recente do Python 3
3. Durante a instalação, **marque obrigatoriamente a opção** `Add Python to PATH`
4. Conclua a instalação normalmente

> Para verificar: abra o Prompt de Comando e digite `python --version`. Deve aparecer algo como `Python 3.x.x`.

### Passo 2 — Baixar os arquivos do projeto

Certifique-se de que os seguintes arquivos e pastas estão todos no **mesmo diretório**:

- `app.py`
- `index.html`
- `login.html`
- `CAPS_AD.spec`
- `build.bat`
- `requirements.txt`
- `icone.ico`
- `assets/` (pasta com os arquivos CSS e JS da interface)

> Antes de compilar, instale as dependências conforme descrito na seção [Dependências — requirements.txt](#dependências--requirementstxt).

### Passo 3 — Executar o compilador

1. Navegue até a pasta do projeto
2. Dê **dois cliques** no arquivo `build.bat`
3. Uma janela de terminal será aberta — aguarde o processo completo

O script `build.bat` executa automaticamente as seguintes etapas:

| Etapa | O que faz                                                    |
| ----- | ------------------------------------------------------------ |
| 1/4   | Instala o PyInstaller e o Flask via `pip`                    |
| 2/4   | Limpa compilações anteriores (pastas `dist/` e `build/`)     |
| 3/4   | Compila o executável com o PyInstaller usando `CAPS_AD.spec` |
| 4/4   | Cria um atalho na Área de Trabalho com o ícone personalizado |

> A compilação pode levar **2 a 5 minutos** dependendo da velocidade do computador.

### Passo 4 — Verificar o resultado

Ao finalizar, você verá a mensagem:

```
================================================
   Executável gerado com sucesso em dist\
================================================
```

O executável estará em:

```
<pasta do projeto>\dist\CAPS AD - Fichas Inteligentes.exe
```

Um atalho chamado **CAPS AD** também será criado na Área de Trabalho.

---

## Primeiro Acesso

### Iniciando o sistema

1. Dê **dois cliques** no atalho `CAPS AD` da Área de Trabalho (ou no `.exe` em `dist/`)
2. O sistema iniciará e o navegador abrirá automaticamente em `http://127.0.0.1:5000`
3. A tela de login será exibida

### Credenciais padrão

Na primeira execução, o sistema cria automaticamente o seguinte usuário administrador:

| Campo   | Valor         |
| ------- | ------------- |
| Usuário | `admin`       |
| Senha   | `admin123`    |
| Perfil  | Administrador |

> ⚠️ **IMPORTANTE:** Altere a senha do `admin` imediatamente após o primeiro acesso!

### Alterando a senha inicial

1. Faça login com `admin` / `admin123`
2. Acesse as configurações do perfil no menu do sistema
3. Utilize a opção **Alterar Senha**
4. A nova senha deve ter **no mínimo 6 caracteres**

---

## Funcionalidades

### Gestão de Fichas

- **Criar** fichas de pacientes com CPF, nome, status e dados completos
- **Editar** fichas existentes com salvamento automático
- **Excluir** fichas (exclusão lógica — dados são preservados no banco)
- **Listar** todas as fichas ativas com filtros e busca
- Status possíveis: `rascunho`, `ativo`, `encerrado`, entre outros

### Gestão de Usuários (somente Administradores)

- **Criar** novos usuários com perfil `admin` ou `operador`
- **Editar** perfil e permissões de usuários existentes
- **Redefinir senha** de qualquer usuário
- **Ativar/desativar** contas sem excluir os dados
- **Excluir** usuários (exceto a própria conta logada)

### Perfis de Acesso

| Perfil     | Fichas       | Usuários               |
| ---------- | ------------ | ---------------------- |
| `admin`    | Acesso total | Gerenciamento completo |
| `operador` | Acesso total | Sem acesso             |

### Informações do Sistema (`/api/info`)

- Endereços IP da máquina na rede local
- Porta do servidor (5000)
- Nome do computador (hostname)
- Sistema operacional e versão do Python
- Caminho da pasta de dados

---

## Segurança

O sistema implementa diversas camadas de proteção:

### Autenticação

- Senhas armazenadas com **PBKDF2-SHA256** com **260.000 iterações** e salt aleatório — padrão recomendado pelo NIST
- Cada usuário tem um salt único gerado com `secrets.token_hex(16)`
- Sessões com duração de **8 horas** (`PERMANENT_SESSION_LIFETIME = 28800`)
- Cookie de sessão com `HttpOnly` (JavaScript não acessa) e `SameSite=Lax` (proteção CSRF básica)

### Proteção contra Brute-Force

- Após **5 tentativas de login incorretas** no mesmo IP, o acesso é bloqueado por **5 minutos**
- O contador é zerado automaticamente após login bem-sucedido
- Mensagem de erro informa o tempo restante de bloqueio

### Chave de Sessão Persistente

- Gerada automaticamente com `secrets.token_hex(32)` na primeira execução
- Salva em `%APPDATA%\CAPS_AD\.secret_key`
- Permanece a mesma entre reinicializações (sessões não são invalidadas ao reiniciar)
- Se o arquivo for excluído, **todas as sessões ativas são invalidadas** (todos precisam fazer login novamente)

### Controle de Encerramento Remoto

- O endpoint `/api/shutdown` só pode ser chamado por `127.0.0.1` (a própria máquina)
- Dispositivos remotos (celulares, outros PCs) **não podem encerrar** o servidor

---

## API — Endpoints

Todos os endpoints (exceto `/login` e `/api/login`) exigem autenticação via sessão.

### Autenticação

| Método | Rota          | Descrição               |
| ------ | ------------- | ----------------------- |
| `GET`  | `/login`      | Página de login (HTML)  |
| `POST` | `/api/login`  | Autenticar usuário      |
| `POST` | `/api/logout` | Encerrar sessão         |
| `GET`  | `/api/eu`     | Dados do usuário logado |

### Fichas

| Método  | Rota          | Descrição                                  |
| ------- | ------------- | ------------------------------------------ |
| `GET`   | `/api/fichas` | Listar todas as fichas ativas              |
| `POST`  | `/api/fichas` | Criar nova ficha                           |
| `PATCH` | `/api/fichas` | Atualizar ficha existente (por `id_banco`) |

### Usuários (somente `admin`)

| Método   | Rota            | Descrição                                 |
| -------- | --------------- | ----------------------------------------- |
| `GET`    | `/api/usuarios` | Listar todos os usuários                  |
| `POST`   | `/api/usuarios` | Criar novo usuário                        |
| `PATCH`  | `/api/usuarios` | Atualizar usuário (senha, perfil, status) |
| `DELETE` | `/api/usuarios` | Excluir usuário                           |

### Sistema

| Método | Rota                 | Descrição                              |
| ------ | -------------------- | -------------------------------------- |
| `GET`  | `/api/info`          | Informações de rede e sistema          |
| `POST` | `/api/shutdown`      | Encerrar o servidor (apenas localhost) |
| `POST` | `/api/alterar_senha` | Alterar própria senha                  |

### Exemplos de uso da API

**Login:**

```json
POST /api/login
{ "usuario": "admin", "senha": "admin123" }
```

**Criar ficha:**

```json
POST /api/fichas
{ "cpf": "000.000.000-00", "nome": "Nome do Paciente", "status": "ativo" }
```

**Atualizar ficha:**

```json
PATCH /api/fichas
{ "id_banco": 1, "status": "encerrado", "observacoes": "Alta em 01/01/2025" }
```

---

## Banco de Dados

O banco de dados é **SQLite**, armazenado em `%APPDATA%\CAPS_AD\banco_dados.db`.

### Tabela `fichas`

| Coluna   | Tipo         | Descrição                                             |
| -------- | ------------ | ----------------------------------------------------- |
| `id`     | INTEGER (PK) | Identificador único auto-incrementado                 |
| `cpf`    | TEXT         | CPF do paciente (até 20 caracteres)                   |
| `nome`   | TEXT         | Nome do paciente (até 200 caracteres)                 |
| `status` | TEXT         | Status da ficha (ex: `ativo`, `rascunho`, `excluido`) |
| `dados`  | TEXT         | JSON com todos os dados da ficha                      |

> A exclusão é **lógica**: fichas excluídas recebem `status = "excluido"` e são filtradas na listagem, mas permanecem no banco.

### Tabela `usuarios`

| Coluna    | Tipo          | Descrição                            |
| --------- | ------------- | ------------------------------------ |
| `id`      | INTEGER (PK)  | Identificador único                  |
| `usuario` | TEXT (UNIQUE) | Nome de login                        |
| `salt`    | TEXT          | Salt aleatório para hashing da senha |
| `senha_h` | TEXT          | Hash PBKDF2-SHA256 da senha          |
| `perfil`  | TEXT          | `admin` ou `operador`                |
| `ativo`   | INTEGER       | `1` = ativo, `0` = desativado        |

---

## Acesso em Rede Local

O sistema pode ser acessado por outros dispositivos na mesma rede (Wi-Fi ou cabo), sem necessidade de instalação adicional.

### Como acessar de outro dispositivo

1. Descubra o IP da máquina servidora consultando `/api/info` ou via `ipconfig` no Prompt de Comando
2. No dispositivo remoto (celular, tablet, outro PC), abra o navegador
3. Acesse: `http://<IP_DO_SERVIDOR>:5000`
   - Exemplo: `http://192.168.1.10:5000`
4. Faça login normalmente

### Observações importantes

- O servidor ouve em `0.0.0.0:5000` (aceita conexões de qualquer IP da rede)
- **O Firewall do Windows pode bloquear** o acesso remoto — consulte a seção de solução de problemas
- Apenas o computador servidor pode encerrar o sistema pelo botão de desligar
- Todos os dados são centralizados no servidor; dispositivos remotos apenas visualizam/editam

---

## Manutenção e Backup

### Backup dos dados

Para fazer backup completo do sistema, copie a pasta:

```
C:\Users\<SeuUsuário>\AppData\Roaming\CAPS_AD\
```

Ela contém:

- `banco_dados.db` — **todas as fichas e usuários**
- `.secret_key` — chave de sessão (opcional no backup)

> Dica: O Windows Explorer oculta a pasta `AppData` por padrão. Cole o caminho `%APPDATA%\CAPS_AD` diretamente na barra de endereços do Explorer.

### Restaurar backup

1. Encerre o sistema (feche o navegador e encerre o `.exe` na bandeja do sistema ou pelo Gerenciador de Tarefas)
2. Substitua o arquivo `banco_dados.db` pelo arquivo de backup
3. Reinicie o sistema

### Recompilar após alterações no código

Se o código-fonte (`app.py`, `index.html`, `login.html`) for alterado, é necessário recompilar:

1. Execute novamente o `build.bat`
2. O script limpa a compilação anterior automaticamente
3. O novo `.exe` substituirá o anterior em `dist/`

---

## Solução de Problemas

### O navegador não abre automaticamente

- Abra manualmente o navegador e acesse `http://127.0.0.1:5000`
- Verifique se o `.exe` está em execução (aparece no Gerenciador de Tarefas)

### "Porta 5000 já está em uso"

Outro processo está usando a porta 5000. Para liberar:

1. Abra o Prompt de Comando como Administrador
2. Execute: `netstat -ano | findstr :5000`
3. Identifique o PID do processo
4. Execute: `taskkill /PID <número_pid> /F`

### Outros dispositivos não conseguem acessar o sistema

O Firewall do Windows pode estar bloqueando a porta 5000. Para liberar:

1. Pesquise "Firewall do Windows Defender" no menu Iniciar
2. Clique em "Configurações avançadas"
3. Selecione "Regras de Entrada" → "Nova Regra"
4. Tipo: **Porta** → TCP → Porta específica: **5000**
5. Ação: **Permitir a conexão**
6. Aplicar a todos os perfis (Domínio, Privado, Público)
7. Dê um nome como `CAPS AD` e salve

### Login não funciona após reinstalar ou mover o executável

Se o arquivo `.secret_key` foi deletado ou a pasta `%APPDATA%\CAPS_AD` foi recriada, todas as sessões são invalidadas. Basta fazer login novamente — os dados das fichas não são afetados.

### Usuário esqueceu a senha

Somente o administrador pode redefinir senhas de outros usuários via painel de usuários. Se o próprio administrador esqueceu a senha, é necessário intervenção direta no banco de dados SQLite (requer software como [DB Browser for SQLite](https://sqlitebrowser.org/)).

### Erro na compilação: "Python não encontrado"

Python não está no PATH do sistema. Reinstale o Python marcando a opção **"Add Python to PATH"**.

### Erro na compilação: módulo não encontrado

Execute manualmente no Prompt de Comando:

```
pip install pyinstaller flask
```

Em seguida, execute o `build.bat` novamente.

---

## Informações Técnicas

| Item                     | Detalhe                                     |
| ------------------------ | ------------------------------------------- |
| Linguagem backend        | Python 3.8+                                 |
| Framework web            | Flask                                       |
| Banco de dados           | SQLite 3                                    |
| Empacotamento            | PyInstaller (modo one-file)                 |
| Porta padrão             | 5000                                        |
| Hash de senha            | PBKDF2-SHA256 com 260.000 iterações         |
| Duração da sessão        | 8 horas                                     |
| Proteção brute-force     | 5 tentativas → bloqueio de 5 minutos por IP |
| Compressão do executável | UPX habilitado                              |

---

_Sistema desenvolvido para uso interno do CAPS AD Teresina — Piauí._
