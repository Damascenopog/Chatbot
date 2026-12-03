# Vapt — Chatbot WhatsApp + CRM Integrado & Dashboard BI

> **Nome do Chatbot:** **Vapt** — Veja a apresentação comercial em [`Apresentacao-Vapt-Chatbot.pdf`](./Apresentacao-Vapt-Chatbot.pdf).

Plataforma completa de atendimento automatizado, captação de leads, fechamento de planos, gestão de assinantes (CRM), auto-consulta de credenciais, régua de cobrança proativa, atendimento humano multi-agente e Business Intelligence (BI) para WhatsApp — construída com **Evolution API v2 (Baileys)**, **n8n**, **PostgreSQL**, **Redis**, **Chatwoot** e **Python**.

> [!NOTE]
> **Roadmap — Gateway de Pagamento Automático (PIX):** Atualmente o fechamento do pedido registra os dados no CRM e aciona o atendente humano para conferência do pagamento. A arquitetura completa para validação financeira 100% automática via webhook (Mercado Pago, Asaas ou EFI Bank) está documentada em [`DOC_GATEWAY_PAGAMENTO.md`](file:///home/damasceno/Documentos/projetos/Chatbot/DOC_GATEWAY_PAGAMENTO.md).

---

## 📑 Índice

1. [Arquitetura do Ecossistema](#-1-arquitetura-do-ecossistema)
2. [Catálogo Completo de Funcionalidades Atuais](#-2-catálogo-completo-de-funcionalidades-atuais)
   - [2.1 Executável Windows (.exe) e Launchers Automatizados](#21-executável-windows-exe-e-launchers-automatizados)
   - [2.2 Painel de Controle Interativo (15 Funções Administrativas)](#22-painel-de-controle-interativo-15-funções-administrativas)
   - [2.3 Captação de Informações e Fluxo de Fechamento de Plano](#23-captação-de-informações-e-fluxo-de-fechamento-de-plano)
   - [2.4 CRM Integrado e Menus Dinâmicos por Perfil](#24-crm-integrado-e-menus-dinâmicos-por-perfil)
   - [2.5 Auto-Consulta e Gestão de Credenciais do App (IPTV)](#25-auto-consulta-e-gestão-de-credenciais-do-app-iptv)
   - [2.6 Régua de Cobrança Automática Proativa e Anti-Spam](#26-régua-de-cobrança-automática-proativa-e-anti-spam)
   - [2.7 Transbordo Humano, Proteção Anti-Ban e Chatwoot Anti-Falha](#27-transbordo-humano-proteção-anti-ban-e-chatwoot-anti-falha)
   - [2.8 Dashboard Web de Métricas e BI em Tempo Real (Porta 8085)](#28-dashboard-web-de-métricas-e-bi-em-tempo-real-porta-8085)
   - [2.9 Sistema de Backups Rotativos e Testes E2E](#29-sistema-de-backups-rotativos-e-testes-e2e)
3. [Pré-requisitos e Portas](#-3-pré-requisitos-e-portas)
4. [Inicialização Rápida](#-4-inicialização-rápida)
5. [Configuração Manual Passo a Passo](#-5-configuração-manual-passo-a-passo)
6. [Estrutura de Arquivos do Projeto](#-6-estrutura-de-arquivos-do-projeto)
7. [Segurança e Boas Práticas](#-7-segurança-e-boas-práticas)

---

## 🏗️ 1. Arquitetura do Ecossistema

O sistema opera em uma rede isolada Docker (`chatbot-net`) integrada ao servidor local de métricas:

| Componente | Container / Processo | Porta | Papel no Sistema |
|---|---|:---:|---|
| **Evolution API v2** | `evolution-api` | `8080` | Gateway WhatsApp (Baileys), envio de texto/mídia, rejeição de chamadas e ponte com Chatwoot |
| **n8n Engine** | `n8n` | `5678` | Orquestrador do fluxo (25 nós: webhooks, regras de negócio JS, queries SQL atômicas e cron) |
| **PostgreSQL CRM** | `chatbot-postgres` | `5432` (int.) | Banco relacional principal da Evolution API + tabelas `crm_clientes` e `crm_historico_pedidos` |
| **Redis** | `chatbot-redis` | `6379` (int.) | Cache de sessões WhatsApp (DB `0`) e fila Sidekiq/configurações do Chatwoot (DB `1`) |
| **Chatwoot Web & Worker** | `chatwoot-web` / `chatwoot-worker` | `3000` | Central de atendimento humano multi-agente sincronizada com o WhatsApp |
| **Chatwoot Postgres** | `chatwoot-postgres` | `5432` (int.) | Banco dedicado (`pgvector:pg16`) do Chatwoot (`chatwoot_production`) |
| **Dashboard BI & API** | `dashboard.py` (embutido no `.exe`) | `8085` | Servidor HTTP multi-thread + API REST de indicadores financeiros, funil e ações rápidas |

---

## ⚙️ 2. Catálogo Completo de Funcionalidades Atuais

### 2.1 Executável Windows (`.exe`) e Launchers Automatizados
Os arquivos [`Chatbot-Imporplay.exe`](file:///home/damasceno/Documentos/projetos/Chatbot/Chatbot-Imporplay.exe) (binário standalone Windows x64), [`iniciar.py`](file:///home/damasceno/Documentos/projetos/Chatbot/iniciar.py) e [`start.py`](file:///home/damasceno/Documentos/projetos/Chatbot/start.py) executam **9 rotinas automáticas de bootstrap** ao iniciar:
1. **Validação de Infraestrutura:** Verifica se o Docker e o Docker Compose estão instalados e com o daemon em execução.
2. **Auto-Instalação Python:** Verifica e instala `requests` e `qrcode` (com fallback automático `--break-system-packages` em sistemas Linux PEP 668 ou uso nativo da stdlib).
3. **Provisionamento Criptográfico do `.env`:** Caso o `.env` não exista, gera-o automaticamente com chaves aleatórias seguras (`secrets.token_hex`) para Postgres, Evolution API, n8n e Chatwoot.
4. **Orquestração de Containers:** Executa `docker compose up -d` e aguarda os healthchecks da Evolution API e do n8n responderem.
5. **Inicialização do Schema CRM:** Aplica de forma idempotente o DDL [`init-crm.sql`](file:///home/damasceno/Documentos/projetos/Chatbot/init-crm.sql) criando tabelas e índices compostos B-Tree.
6. **Backup Preventivo de Inicialização:** Gera automaticamente um dump `.sql` do banco antes de iniciar a operação, mantendo rotação dos 10 mais recentes em `backups/`.
7. **Auto-Reparo Silencioso do Chatwoot:** Garante `WEBHOOK_TIMEOUT = 30s`, corrige a URL interna do canal para `http://evolution-api:8080/chatwoot/webhook/chatbot-filmes` e limpa o cache Redis DB `1`.
8. **Servidor do Dashboard em Background:** Inicia `dashboard.py` em uma daemon thread na porta `8085`.
9. **Provisionamento WhatsApp & n8n:** Cria a instância `chatbot-filmes` (caso não exista), vincula o webhook `MESSAGES_UPSERT` para `http://n8n:5678/webhook/whatsapp-webhook`, exibe QR Code no terminal/navegador se desconectado e verifica o workflow no n8n (**respeitando o estado pausado** caso o administrador tenha desativado o bot).

*(Para recompilar o `.exe` no Windows após alterações, basta executar [`compilar_exe.bat`](file:///home/damasceno/Documentos/projetos/Chatbot/compilar_exe.bat)).*

---

### 2.2 Painel de Controle Interativo (15 Funções Administrativas)
Ao abrir o `.exe` ou rodar `python3 iniciar.py`, o administrador dispõe de 15 ferramentas no terminal:

| Opção | Função | O que faz exatamente |
|:---:|---|---|
| **`[1]`** | **Verificar Status Geral** | Checa conexão do WhatsApp (`open`/`close`) e lista todos os containers (`docker compose ps`). |
| **`[2]`** | **Executar Teste E2E** | Roda [`test-e2e.js`](file:///home/damasceno/Documentos/projetos/Chatbot/test-e2e.js) simulando 8 etapas completas (lead, planos, compra, credenciais, pausa e cobrança). |
| **`[3]`** | **Conectar WhatsApp / QR Code** | Abre a página de conexão no navegador e renderiza o QR Code em ASCII diretamente no terminal. |
| **`[4]`** | **Ver Logs do n8n** | Exibe streaming de logs em tempo real do container `n8n`. |
| **`[5]`** | **Ver Logs da Evolution API** | Exibe streaming de logs em tempo real do container `evolution-api`. |
| **`[6]`** | **Abrir Interfaces Web** | Abre simultaneamente no navegador: n8n (`5678`), Chatwoot (`3000`), Evolution (`8080`) e Dashboard (`8085`). |
| **`[7]`** | **Reiniciar Serviços** | Executa `docker compose restart` em toda a stack. |
| **`[8]`** | **Parar Serviços** | Executa `docker compose down` encerrando os containers com segurança. |
| **`[9]`** | **Consultar Clientes no CRM** | Exibe relatório tabular dos últimos 25 clientes com status em tempo real, plano, validade em dias, etapa, modo humano e total de compras. |
| **`[10]`** | **Fazer Backup do CRM** | Executa `pg_dump` imediato para `backups/crm_backup_YYYYMMDD_HHMMSS.sql` (retendo os 10 últimos). |
| **`[11]`** | **Cadastrar/Editar Credenciais** | Sanitiza o telefone e permite gravar `login_app`, `senha_app` e `servidor_dns` do cliente no PostgreSQL. |
| **`[12]`** | **Disparar Régua de Cobrança** | Aciona sob demanda o webhook `/webhook/executar-cobranca` (com fallback direto via Docker). |
| **`[13]`** | **Diagnosticar/Corrigir Chatwoot** | Reaplica timeout de 30s, corrige rota interna de webhook e limpa cache Redis para eliminar erros de envio. |
| **`[14]`** | **Abrir Dashboard de Métricas** | Abre `http://localhost:8085` no navegador padrão. |
| **`[15]`** | **Ativar / Pausar Robô no n8n** | Consulta o estado atual do workflow e permite publicar (ativar) ou despublicar (pausar) o atendimento automático sem precisar abrir o navegador. |
| **`[0]`** | **Sair do Painel** | Fecha a janela do terminal mantendo os containers Docker ativos em segundo plano. |

---

### 2.3 Captação de Informações e Fluxo de Fechamento de Plano
O workflow [`n8n-workflow-chatbot.json`](file:///home/damasceno/Documentos/projetos/Chatbot/n8n-workflow-chatbot.json) (25 nós) conduz toda a jornada de qualificação e venda persistindo cada passo no banco:

1. **Extração, Filtro e Suporte a `@lid` (`Extrair e Validar Mensagem`):**
   - Captura texto de mensagens simples (`conversation`), textos longos/respostas (`extendedTextMessage`), legendas de foto/vídeo e cliques em botões/listas.
   - Normaliza acentuação e caixa (`cleanMsg`) para reconhecimento tolerante a erros de digitação.
   - Ignora automaticamente mensagens enviadas pelo próprio número (`fromMe`), grupos (`@g.us`), status (`status@broadcast`), reações (`reactionMessage`), eventos internos (`protocolMessage`) e mídias vazias sem texto.
   - **Compatibilidade com WhatsApp Privacy LID (`@lid`):** Se a mensagem vier de um identificador `@lid` acompanhado de `remoteJidAlt` (`@s.whatsapp.net`), extrai o número real do cliente; caso seja um `@lid` puro, preserva o sufixo `@lid` para garantir entrega perfeita pela Evolution API.
2. **Captação Automática do Lead (`Consultar ou Criar no CRM`):**
   - No primeiro contato, realiza `INSERT ... ON CONFLICT (telefone) DO UPDATE` capturando automaticamente **telefone**, **JID** e **nome do perfil WhatsApp (`pushName`)**, classificando o contato e calculando `status_real` e `dias_restantes` em tempo real.
3. **Apresentação Visual (`Enviar Imagem do Menu` + `Enviar Menu Principal`):**
   - Na primeira saudação do lead (`banner_enviado = false`), envia o banner promocional (`MENU_BANNER_URL`) seguido do menu principal numerado, marcando `banner_enviado = true` para não repetir a imagem a cada mensagem.
4. **Escolha do Plano (`etapa_conversa = 'aguardando_plano'`):**
   - Apresenta catálogo estruturado e valida a escolha (`1` a `4`), gravando `plano_pendente`, `dias_pendentes` e `valorPlano`:
     - **`1` — Plano Diário (24h):** R\$ 2,00 (`1 dia`)
     - **`2` — Plano 14 Dias:** R\$ 15,00 (`14 dias`)
     - **`3` — Plano Solteiro (Mensal):** R\$ 25,00 (`30 dias`)
     - **`4` — Plano Família (Mensal):** R\$ 30,00 (`30 dias`)
   - Caso digite uma opção inválida, reexibe os planos orientando a digitar `1`–`4` ou `MENU`.
5. **Captação da Forma de Pagamento (`etapa_conversa = 'aguardando_pagamento'`):**
   - Solicita e reconhece `1` (`PIX`), `2` (`Cartão` / `cartao de credito`) ou `3` (`Boleto`), por número ou por extenso.
6. **Fechamento Atômico do Pedido e Notificação (`Atualizar CRM após Pedido`):**
   - Em uma única transação SQL (`WITH updated AS (...) INSERT INTO crm_historico_pedidos ...`):
     - Grava `plano_atual`, `forma_pagamento` e `status = 'ativo'`.
     - **Validade Acumulativa Inteligente:** Calcula `GREATEST(COALESCE(data_expiracao, NOW()), NOW()) + INTERVAL 'X days'` — se um cliente ativo renovar com 10 dias restantes, soma +30 dias totalizando **40 dias** sem perder saldo!
     - Incrementa `total_compras + 1` e insere o registro auditável em `crm_historico_pedidos` com o **valor exato do plano**.
     - Pausa o bot para aquele contato (`em_atendimento = true`) para atuação humana.
   - Dispara simultaneamente:
     - **Alerta de Venda para o Atendente (`WHATSAPP_ATENDENTE`):** Envia ficha completa (Nome, WhatsApp, Plano, Forma de Pagamento e Dias de Validade).
     - **Confirmação ao Cliente:** Informa que o pedido foi registrado e encaminhado ao atendente.

---

### 2.4 CRM Integrado e Menus Dinâmicos por Perfil
O banco PostgreSQL mantém duas tabelas principais indexadas (`crm_clientes` e `crm_historico_pedidos`). A cada mensagem recebida, o bot adapta o menu e as ações conforme o estágio real do cliente:

| Perfil Detectado | Condição em Tempo Real | Menu Apresentado e Opções Disponíveis |
|---|---|---|
| **Novo Lead** | Sem `data_expiracao` | Banner (1ª vez) + Menu de Vendas:<br>`1` Planos e Preços • `2` Teste Grátis • `3` Suporte Técnico • `5` Falar com Atendente |
| **Assinante Ativo (VIP)** | `data_expiracao >= NOW()` | Saudação VIP exibindo **Plano Atual**, **Data de Vencimento** e **Dias Restantes**:<br>`1` Suporte Técnico • `2` Renovar/Estender Plano • `3` Trocar de Plano (Upgrade) • `4` Ver Meus Dados de Acesso • `5` Falar com Atendente |
| **Assinante Expirado** | `data_expiracao < NOW()` | Alerta de plano vencido com data de expiração:<br>`1` Renovar mesmo plano em 1 clique (mantendo duração e preço originais) • `2` Ver todos os planos e preços • `3` Suporte Técnico • `5` Falar com Atendente |

**Atalhos de Linguagem Natural Reconhecidos:**
Além dos números, o bot entende comandos diretos em qualquer etapa do menu:
- `menu` → Reseta etapas pendentes e volta ao menu correspondente ao perfil do cliente.
- `renovar` → Vai direto para seleção de pagamento do plano atual do cliente.
- `plano` / `preco` → Abre a tabela de planos e preços.
- `teste` / `gratis` → Exibe instruções do Teste Grátis de 30 min e oferta do Plano Diário (R\$ 2,00).
- `suporte` / `ajuda` / `defeito` / `instala` → Envia guia passo a passo de resolução rápida (reinstalação, reboot de TV/roteador, conferência de login e lista de aparelhos compatíveis).
- `login` / `senha` / `usuario` / `dados de acesso` → Entrega credenciais do app (para assinantes ativos).
- `atendente` / `humano` → Transfere imediatamente para atendimento humano.
- `encerrar` / `finalizar` → Finaliza o modo de atendimento humano e reativa o bot.

---

### 2.5 Auto-Consulta e Gestão de Credenciais do App (IPTV)
- **Pelo Cliente no WhatsApp (Self-Service 24h):** Assinantes ativos que enviam `4` (ou palavras como `login`/`senha`) recebem automaticamente seu **Usuário (`login_app`)**, **Senha (`senha_app`)** e **Servidor/DNS (`servidor_dns`)**. Caso o atendente ainda não tenha cadastrado as credenciais daquele cliente, o bot informa que o plano está ativo e orienta a digitar `5` para recebê-las.
- **Pelo Administrador no Painel (`Opção [11]`):** Permite localizar qualquer cliente pelo telefone e cadastrar/atualizar login, senha e DNS diretamente no PostgreSQL.

---

### 2.6 Régua de Cobrança Automática Proativa e Anti-Spam
O workflow possui dois gatilhos dedicados (`Agendador Régua de Cobrança` via Cron diário às **10:00** no fuso `America/Sao_Paulo` e `Disparar Cobrança Manualmente` via `POST /webhook/executar-cobranca`):
- **Sincronização Automática de Expirados:** Atualiza `status = 'expirado'` para qualquer assinatura cuja `data_expiracao` tenha passado.
- **3 Níveis de Aviso Personalizado:**
  1. **Pré-Vencimento (`D-3` — faltam 3 dias):** Lembrete amigável convidando a responder `RENOVAR`.
  2. **Dia do Vencimento (`D0` — vence hoje):** Alerta urgente para não perder o sinal.
  3. **Pós-Vencimento (`D+1` — venceu ontem):** Mensagem de recuperação/reativação em 1 clique.
- **Proteção Anti-Spam:** Grava `ultimo_aviso_cobranca = CURRENT_DATE` após cada disparo e ignora clientes já notificados no dia, permitindo executar a régua múltiplas vezes sem duplicar mensagens.

---

### 2.7 Transbordo Humano, Proteção Anti-Ban e Chatwoot Anti-Falha
- **Silenciamento Absoluto em Atendimento Humano:** Quando o cliente solicita atendente (`5`) ou conclui um pedido, `em_atendimento` passa para `true`. Enquanto ativo, o robô **não intercepta nem responde** nenhuma mensagem da conversa até que o atendente ou o cliente envie `Encerrar` (ou `finalizar`).
- **Humanização & Anti-Ban:** Todos os disparos utilizam delay de digitação (`1200ms` a `1500ms`), além de rejeição automática de ligações de voz (`rejectCall: true`) com mensagem orientativa.
- **Integração Chatwoot Resiliente (`http://localhost:3000`):**
  - Sincronização bidirecional de contatos e mensagens para múltiplos agentes humanos.
  - **Proteção Anti-Timeout Definitiva:** Configura automaticamente `WEBHOOK_TIMEOUT = 30s` no banco do Chatwoot e aponta o webhook para `http://evolution-api:8080/chatwoot/webhook/chatbot-filmes`, eliminando os erros `Net::ReadTimeout` e `Errno::ECONNREFUSED` ("mensagem não enviada").

---

### 2.8 Dashboard Web de Métricas e BI em Tempo Real (Porta `8085`)
Implementado em [`dashboard.py`](file:///home/damasceno/Documentos/projetos/Chatbot/dashboard.py) (zero dependências externas, compatível com `.exe`), acessível em **`http://localhost:8085`**:
- **Barra de Status Ao Vivo:** Verifica em tempo real a conectividade do PostgreSQL, o estado da sessão WhatsApp (`open`/`close`) e se o robô no n8n está **Ativo** ou **Pausado**.
- **KPIs Financeiros:**
  - **MRR Estimado:** Soma mensalizada exclusivamente das assinaturas vigentes (`data_expiracao >= NOW()`).
  - **Faturamento Total & Últimos 30 Dias:** Soma real dos pedidos concluídos em `crm_historico_pedidos`.
  - **Ticket Médio:** Valor médio por venda concluída.
- **KPIs de Funil & Retenção:**
  - **Assinantes Vigentes, Leads, Expirados e Em Atendimento Humano.**
  - **Taxa de Conversão (%):** Proporção de contatos que já realizaram ao menos 1 compra.
  - **Taxa de Churn (%):** Proporção de compradores atualmente expirados.
  - **Taxa de Retenção / Recompra (%):** Proporção de compradores recorrentes (`total_compras >= 2`).
- **Gráficos Interativos (Chart.js):** Distribuição de Planos Vigentes (Doughnut) e Formas de Pagamento (Pie).
- **Tabelas Operacionais:**
  - **Próximos Vencimentos:** Top 10 clientes ordenados por data de expiração, com badges coloridos por criticidade (Vermelho: vencido, Âmbar: $\le 3$ dias, Amarelo: $\le 7$ dias, Verde: $> 7$ dias), data do último aviso e botão direto para abrir conversa no WhatsApp (`wa.me`).
  - **Últimos Pedidos:** Histórico recente com ID, telefone, plano, valor, pagamento e data/hora.
- **Ações Rápidas em 1 Clique:** Botões no topo para **Disparar Cobrança Agora** (`POST /api/actions/trigger-billing`) e **Backup CRM** (`POST /api/actions/backup`), com auto-refresh a cada 30s.
- **Hardening de Segurança Web:** Construção segura de DOM via `createElement`/`textContent` (imune a Stored XSS vindo de nomes do WhatsApp), cabeçalhos `X-Frame-Options: DENY`, `X-Content-Type-Options: nosniff`, `Content-Security-Policy` e bloqueio de CSRF cross-site via `Sec-Fetch-Site`.

---

### 2.9 Sistema de Backups Rotativos e Testes E2E
- **Backups SQL (`backups/`):** Gerados automaticamente a cada inicialização, pelo menu `[10]` ou pelo botão Web do Dashboard, mantendo retenção automática dos **10 arquivos `.sql` mais recentes**.
- **Suíte E2E ([`test-e2e.js`](file:///home/damasceno/Documentos/projetos/Chatbot/test-e2e.js)):** Testa ponta a ponta os 8 passos críticos do fluxo (reset `Encerrar`, saudação de novo lead, listagem de planos, escolha do plano, pagamento PIX e ativação no CRM, auto-consulta de credenciais, encerramento e disparo da régua de cobrança).

---

## 💻 3. Pré-requisitos e Portas

- **Sistema Operacional:** Windows 10/11, Linux ou macOS.
- **Docker:** Docker Desktop (Windows/macOS) ou Docker Engine + Compose Plugin (Linux).
- **Portas Locais Utilizadas:**
  - `8080` — Evolution API (WhatsApp)
  - `5678` — n8n (Editor e Webhooks)
  - `3000` — Chatwoot (Painel de Atendimento Humano)
  - `8085` — Dashboard Web de Métricas & CRM (`127.0.0.1`)

---

## 🚀 4. Inicialização Rápida

### No Windows (Recomendado — Executável `.exe`)
Basta dar duplo clique em:
```text
Chatbot-Imporplay.exe
```

### No Linux, macOS ou Windows (Via Python)
```bash
python3 iniciar.py
# ou: python3 start.py
```

### Subir Apenas o Dashboard de Métricas Separadamente
```bash
python3 dashboard.py 8085
```

---

## 🛠️ 5. Configuração Manual Passo a Passo

Caso prefira operar manualmente sem o launcher automatizado:

1. **Configurar `.env`:**
   ```bash
   cp .env.example .env
   ```
   Edite `.env` preenchendo senhas fortes, `EVOLUTION_API_KEY`, `N8N_ENCRYPTION_KEY`, `CHATWOOT_SECRET_KEY_BASE` e `WHATSAPP_ATENDENTE`.

2. **Subir os Containers e Criar Tabelas do CRM:**
   ```bash
   docker compose up -d
   docker exec -i chatbot-postgres psql -U evolution -d evolution < init-crm.sql
   ```

3. **Configurar Instância WhatsApp e Webhook (PowerShell):**
   ```powershell
   .\setup-evolution.ps1
   .\gerar-qrcode.ps1
   ```
   *(Ou acesse `http://localhost:8080/instance/connect/chatbot-filmes` para escanear o QR Code).*

4. **Importar Workflow no n8n:**
   - Acesse <http://localhost:5678>, importe [`n8n-workflow-chatbot.json`](file:///home/damasceno/Documentos/projetos/Chatbot/n8n-workflow-chatbot.json), vincule a credencial PostgreSQL (`chatbot-postgres`, banco `evolution`) e ative o workflow quando desejar iniciar o atendimento automático.

5. **Conectar o Chatwoot (Opcional / Recomendado):**
   - Crie sua conta de administrador em <http://localhost:3000>, copie o **Token de Acesso** em *Configurações do Perfil* e execute:
   ```powershell
   .\conectar-chatwoot.ps1 -ChatwootToken "SEU_TOKEN_AQUI"
   ```

---

## 📂 6. Estrutura de Arquivos do Projeto

| Arquivo | Descrição |
|---|---|
| [`Chatbot-Imporplay.exe`](file:///home/damasceno/Documentos/projetos/Chatbot/Chatbot-Imporplay.exe) | Executável Windows (x64) completo com bootstrap automático, Dashboard embutido e menu de 15 opções |
| [`iniciar.py`](file:///home/damasceno/Documentos/projetos/Chatbot/iniciar.py) / [`start.py`](file:///home/damasceno/Documentos/projetos/Chatbot/start.py) | Orquestrador Python multiplataforma e painel administrativo no terminal |
| [`dashboard.py`](file:///home/damasceno/Documentos/projetos/Chatbot/dashboard.py) | Servidor Web (`http.server` multi-thread) e API REST do Dashboard BI na porta `8085` |
| [`n8n-workflow-chatbot.json`](file:///home/damasceno/Documentos/projetos/Chatbot/n8n-workflow-chatbot.json) | Workflow completo do n8n (25 nós: máquina de estados CRM, vendas, credenciais e régua de cobrança) |
| [`init-crm.sql`](file:///home/damasceno/Documentos/projetos/Chatbot/init-crm.sql) | Schema PostgreSQL das tabelas `crm_clientes` e `crm_historico_pedidos` + índices B-Tree |
| [`docker-compose.yml`](file:///home/damasceno/Documentos/projetos/Chatbot/docker-compose.yml) | Definição dos 7 serviços Docker (Postgres, Redis, Evolution API, n8n e stack Chatwoot) |
| [`DOC_GATEWAY_PAGAMENTO.md`](file:///home/damasceno/Documentos/projetos/Chatbot/DOC_GATEWAY_PAGAMENTO.md) | Especificação técnica e roadmap para integração de PIX dinâmico com Gateway de Pagamento |
| [`test-e2e.js`](file:///home/damasceno/Documentos/projetos/Chatbot/test-e2e.js) | Suíte automatizada de testes ponta a ponta dos 8 fluxos principais |
| [`compilar_exe.bat`](file:///home/damasceno/Documentos/projetos/Chatbot/compilar_exe.bat) | Script Batch para recompilar `Chatbot-Imporplay.exe` via PyInstaller no Windows |
| [`.env.example`](file:///home/damasceno/Documentos/projetos/Chatbot/.env.example) | Modelo de variáveis de ambiente |
| [`assets/imporplay-banner.jpeg`](file:///home/damasceno/Documentos/projetos/Chatbot/assets/imporplay-banner.jpeg) | Arte institucional de referência do projeto |
| [`setup-evolution.ps1`](file:///home/damasceno/Documentos/projetos/Chatbot/setup-evolution.ps1) | Cria a instância `chatbot-filmes` e registra o webhook v2 para o n8n |
| [`setup-chatwoot.ps1`](file:///home/damasceno/Documentos/projetos/Chatbot/setup-chatwoot.ps1) | Inicializa os serviços do Chatwoot e pré-configura o timeout de 30s |
| [`conectar-chatwoot.ps1`](file:///home/damasceno/Documentos/projetos/Chatbot/conectar-chatwoot.ps1) | Integra a Evolution API ao Chatwoot e aplica rota interna anti-falha |
| [`gerar-qrcode.ps1`](file:///home/damasceno/Documentos/projetos/Chatbot/gerar-qrcode.ps1) | Gera e abre visualizador HTML local do QR Code da instância |
| [`reconectar.ps1`](file:///home/damasceno/Documentos/projetos/Chatbot/reconectar.ps1) | Limpa sessão desconectada e auxilia pareamento por código de 8 dígitos |
| [`criar-instancia.ps1`](file:///home/damasceno/Documentos/projetos/Chatbot/criar-instancia.ps1) | Script auxiliar de recriação rápida da instância e webhook |
| [`set-webhook.ps1`](file:///home/damasceno/Documentos/projetos/Chatbot/set-webhook.ps1) | Reaplica a configuração de webhook v2 na Evolution API |
| [`set-settings.ps1`](file:///home/damasceno/Documentos/projetos/Chatbot/set-settings.ps1) | Configura `groupsIgnore`, `rejectCall` e `readMessages` na instância |
| [`check-status.ps1`](file:///home/damasceno/Documentos/projetos/Chatbot/check-status.ps1) | Consulta rápida do estado de conexão (`open`/`close`) da instância |
| [`test-webhook.ps1`](file:///home/damasceno/Documentos/projetos/Chatbot/test-webhook.ps1) | Dispara payload simulado para testar o webhook do n8n via PowerShell |

---

## 🔒 7. Segurança e Boas Práticas

- **Segredos Isolados:** Nunca versione o arquivo `.env`, dumps `.sql` ou artefatos de sessão QR Code (todos protegidos no [`.gitignore`](file:///home/damasceno/Documentos/projetos/Chatbot/.gitignore)).
- **Bind Local no Dashboard:** Por padrão, o `dashboard.py` escuta apenas em `127.0.0.1:8085` (configurável via `DASHBOARD_HOST`) com cabeçalhos anti-clickjacking, anti-MIME-sniffing, proteção contra DOM XSS e bloqueio CSRF (`Sec-Fetch-Site`).
- **Exposição em Produção:** Não exponha as portas `8080`, `5678`, `3000` ou `8085` diretamente na internet pública sem proxy reverso HTTPS (Nginx/Traefik/Cloudflare Tunnel) e autenticação ativa.
- **Backups:** Antes de atualizar imagens Docker (`docker compose pull`), gere um backup atualizado pela opção `[10]` do painel ou pelo botão **Backup CRM** no Dashboard.
