# Chatbot WhatsApp IMPORPLAY + CRM Integrado

Chatbot de atendimento, vendas e pós-venda para WhatsApp usando Evolution API, n8n, PostgreSQL e Redis, com CRM de clientes integrado e régua de cobrança automática.

### Principais Funcionalidades:

- **Menu Principal e Vendas**:
  - Apresentação visual com banner institucional.
  - Tabela interativa de planos e valores.
  - Liberação de teste grátis.
  - Seleção de plano e solicitação de pagamento (PIX/Cartão/Boleto).
- **CRM Integrado & Máquina de Estados**:
  - Rastreamento completo do ciclo de vida: `lead`, `ativo`, `expirado`.
  - Histórico detalhado de pedidos e renovações.
  - **Menu VIP Personalizado**: Reconhece assinantes ativos exibindo dias restantes de validade.
  - **Menu de Reativação**: Identifica planos vencidos e oferece renovação rápida em 1 clique.
- **Auto-Consulta de Credenciais de Acesso**:
  - Clientes ativos podem consultar login, senha e servidor DNS do app a qualquer momento pelo WhatsApp.
- **Régua de Cobrança Automática Proativa**:
  - Agendamento diário automático (cron às 10h) e disparo sob demanda via webhook.
  - Notificações graduadas: 3 dias antes do vencimento, no dia do vencimento e 1 dia após expiração.
  - Proteção anti-spam inteligente (impede envios duplicados no mesmo dia).
- **Humanização & Proteção Anti-Ban**:
  - Simulação de presença e tempo de digitação humanizado (`composing`) antes dos envios.
- **Suporte & Atendimento Humano**:
  - Transferência para atendimento humano com silenciamento automático do robô.
  - Retomada do bot com a mensagem `Encerrar`.
  - Integração opcional com Chatwoot multi-atendente.
- **Dashboard de Métricas e BI em Tempo Real (`http://localhost:8085`)**:
  - Servidor Web e API REST embutidos em tempo real (Dark Mode moderno com Tailwind e Chart.js).
  - Indicadores financeiros: MRR Estimado, Faturamento Total, Faturamento 30 Dias e Ticket Médio.
  - Indicadores de Funil & CRM: Clientes Ativos, Leads, Expirados, Em Atendimento, Taxa de Conversão (%), Churn (%) e Retenção (%).
  - Gráficos visuais de Planos Mais Vendidos e Formas de Pagamento.
  - Tabela dinâmica de Próximos Vencimentos com dias restantes, status e histórico de avisos.
  - Ações rápidas em 1 clique: Disparo manual da régua de cobrança e backup instantâneo do CRM.
- **Backups e Gestão no Terminal**:
  - Dumps SQL automáticos e rotativos do banco PostgreSQL em `backups/`.
  - Painel interativo via terminal ou executável Windows (.exe).

> [!NOTE]
> **Integração com Gateway de Pagamento Financeiro**: A arquitetura de validação financeira em tempo real (Mercado Pago, Asaas, EFI Bank) está detalhada e documentada para implementação futura no documento [`DOC_GATEWAY_PAGAMENTO.md`](file:///home/damasceno/Documentos/projetos/Chatbot/DOC_GATEWAY_PAGAMENTO.md).

## Pré-requisitos

- Windows, Linux ou macOS.
- Docker Desktop com Docker Compose.
- WhatsApp disponível para escanear o QR Code.
- Uma porta livre para:
  - Evolution API: `8080`
  - n8n: `5678`
  - Chatwoot: `3000`
  - Dashboard de Métricas: `8085`

## 🚀 Inicialização Rápida (Recomendado)

Você pode iniciar tudo de forma 100% automatizada de duas formas:

### Opção 1: No Windows (Arquivo Executável `.exe`)
Dê um duplo clique no executável gerado na raiz:
- **`Chatbot-Imporplay.exe`**

*(Se desejar recompilar o executável no Windows a qualquer momento, execute o script [`compilar_exe.bat`](file:///home/damasceno/Documentos/projetos/Chatbot/compilar_exe.bat))*.

### Opção 2: Via Python (Linux, Windows ou macOS)
```bash
python3 iniciar.py
```
*(ou `python3 start.py`)*

Ambos realizam a verificação de dependências, configuram o `.env`, sobem o Docker, configuram a Evolution API, ativam o n8n e abrem o menu de controle.

---

## 1. Clonar o projeto

```bash
git clone https://github.com/Damascenopog/Chatbot.git
cd Chatbot
```

## 2. Configurar as variáveis de ambiente

No Windows PowerShell:

```powershell
Copy-Item .env.example .env
notepad .env
```

No Linux/macOS:

```bash
cp .env.example .env
nano .env
```

Preencha pelo menos estas variáveis:

```dotenv
POSTGRES_USER=evolution
POSTGRES_PASSWORD=use-uma-senha-forte
POSTGRES_DB=evolution

EVOLUTION_SERVER_URL=http://evolution-api:8080
EVOLUTION_API_KEY=gere-uma-chave-aleatoria

N8N_HOST=localhost
N8N_WEBHOOK_URL=http://localhost:5678/
N8N_ENCRYPTION_KEY=gere-uma-chave-aleatoria-diferente

NOME_EMPRESA=IMPORPLAY
WHATSAPP_ATENDENTE=5511999999999
```

Nunca publique o arquivo `.env`. Ele está protegido pelo `.gitignore`.

## 3. Iniciar os serviços

```bash
docker compose up -d
```

Verifique se os containers estão rodando:

```bash
docker compose ps
```

Acesse:

- Evolution API: <http://localhost:8080>
- n8n: <http://localhost:5678>

## 4. Criar e conectar a instância do WhatsApp

Defina a chave da API na sessão atual do PowerShell:

```powershell
$env:EVOLUTION_API_KEY = "a-mesma-chave-do-arquivo-.env"
```

Execute o script de configuração:

```powershell
.\setup-evolution.ps1
```

Alternativamente, abra no navegador:

```text
http://localhost:8080/instance/connect/chatbot-filmes
```

No WhatsApp do celular:

1. Abra **Configurações**.
2. Entre em **Aparelhos conectados**.
3. Escolha **Conectar um aparelho**.
4. Escaneie o QR Code exibido.

Confirme o estado da conexão:

```powershell
.\check-status.ps1
```

O estado esperado é `open`.

## 5. Importar o workflow no n8n

1. Abra <http://localhost:5678>.
2. Acesse **Workflows**.
3. Escolha **Import from File**.
4. Selecione `n8n-workflow-chatbot.json`.
5. Salve o workflow.
6. Ative o workflow usando o botão de ativação.

O webhook de produção será:

```text
http://localhost:5678/webhook/whatsapp-webhook
```

O workflow envia mensagens para a Evolution API usando o nome da instância `chatbot-filmes`.

## 6. Configurar o webhook da Evolution API

Se o webhook não for configurado automaticamente, execute:

```powershell
.\set-webhook.ps1
```

O endereço usado entre os containers é:

```text
http://n8n:5678/webhook/whatsapp-webhook
```

## 7. Testar

Teste o webhook diretamente:

```powershell
.\test-webhook.ps1
```

Teste a API e a autenticação:

```powershell
.\test-api.ps1
.\test-auth.ps1
```

Envie uma mensagem para o WhatsApp conectado. O bot deve exibir o menu e responder às opções `1`, `2`, `3` e `4`.

## 6. Configurar Atendimento no Chatwoot (Opcional / Recomendado)

O Chatwoot permite que múltiplos atendentes humanos conversem com os clientes pelo mesmo WhatsApp em tempo real:

1. Acesse o painel do Chatwoot no navegador: <http://localhost:3000>
2. Preencha seus dados para criar a conta de Administrador.
3. No menu lateral inferior esquerdo, clique no seu perfil > **Configurações do Perfil**.
4. Role até o final da página e copie o seu **Token de Acesso**.
5. Conecte o WhatsApp ao Chatwoot executando no PowerShell:

```powershell
.\conectar-chatwoot.ps1 -ChatwootToken "seu_token_aqui"
```

A Evolution API criará automaticamente a caixa de entrada no Chatwoot e sincronizará as mensagens.

## Atendimento humano

Quando o cliente escolher `5`, o bot registra o contato em atendimento humano e deixa de responder às mensagens desse contato. O menu permanece pausado durante toda a conversa.

O atendimento pode ser encerrado pelo cliente ou pelo atendente enviando exatamente:

```text
Encerrar
```

Depois disso, o workflow envia uma confirmação, agradece a preferência e volta a processar novas mensagens do contato. A mensagem `finalizar` também continua aceita para compatibilidade.

## Comandos úteis

Ver logs:

```bash
docker compose logs -f n8n
docker compose logs -f evolution-api
```

Reiniciar os serviços:

```bash
docker compose restart
```

Parar os serviços:

```bash
docker compose down
```

Parar e remover os volumes persistentes, apagando dados locais:

```bash
docker compose down -v
```

Use o último comando somente se quiser recriar o banco, a sessão do WhatsApp e os dados do n8n.

## Painel de Controle e Menu Interativo

Ao executar o launcher (`Chatbot-Imporplay.exe`, `python3 iniciar.py` ou `python3 start.py`), você tem acesso ao menu com 14 opções administrativas:

```text
=================================================================
        PAINEL DE CONTROLE - CHATBOT IMPORPLAY
=================================================================
  [1]  Verificar Status Geral (WhatsApp + Serviços)
  [2]  Executar Teste de Ponta a Ponta (E2E)
  [3]  Conectar WhatsApp / Gerar QR Code
  [4]  Ver Logs do n8n em Tempo Real
  [5]  Ver Logs da Evolution API em Tempo Real
  [6]  Abrir Interfaces Web no Navegador (n8n, Chatwoot, Evolution, Dashboard)
  [7]  Reiniciar Todos os Serviços
  [8]  Parar Todos os Serviços
  [9]  Consultar Clientes no CRM (PostgreSQL)
  [10] Fazer Backup do CRM (PostgreSQL)
  [11] Cadastrar/Editar Credenciais do Cliente (Login/Senha)
  [12] Disparar Régua de Cobrança Manualmente (Vencimentos)
  [13] Diagnosticar e Corrigir Chatwoot (Timeout & Rota Anti-Falha)
  [14] Abrir Dashboard de Métricas e CRM Web (Porta 8085)
  [0]  Sair
=================================================================
```

- **Opção [6]**: Abre de uma só vez todas as interfaces nos seus navegadores padrão (n8n, Chatwoot, Evolution API e Dashboard de Métricas).
- **Opção [9]**: Exibe tabela detalhada de clientes no CRM (telefone, plano, status, validade em dias, total de compras).
- **Opção [10]**: Gera um backup compactado `.sql` no diretório `backups/`, mantendo um histórico automático dos últimos 10 backups.
- **Opção [11]**: Permite cadastrar ou atualizar login, senha e servidor DNS de IPTV para qualquer cliente cadastrado.
- **Opção [12]**: Executa imediatamente a régua de cobrança via webhook (`/webhook/executar-cobranca`), avaliando clientes com vencimento próximo ou expirado.
- **Opção [13]**: Diagnostica e corrige automaticamente o Chatwoot (garante `WEBHOOK_TIMEOUT = 30s` e ajusta a rota interna do webhook para `http://evolution-api:8080`, eliminando o erro de mensagens com falha "não enviada").
- **Opção [14]**: Inicia e abre o Dashboard Web interativo em `http://localhost:8085` para visualização em tempo real de MRR, faturamento, conversão, churn e vencimentos.

## Estrutura principal

| Arquivo | Finalidade |
|---|---|
| `dashboard.py` | Servidor Web e API REST embutido (porta 8085) com painel interativo de métricas CRM/Financeiras |
| `docker-compose.yml` | Define Evolution API, n8n, PostgreSQL e Redis |
| `n8n-workflow-chatbot.json` | Workflow importável no n8n (25 nós, CRM atômico, Anti-Ban e Régua) |
| `Chatbot-Imporplay.exe` | Executável Windows (x64) com launcher automatizado e painel interativo |
| `iniciar.py` / `start.py` | Scripts Python de inicialização, configuração e painel administrativo |
| `init-crm.sql` | Esquema DDL do PostgreSQL para as tabelas `crm_clientes` e `crm_historico_pedidos` |
| `DOC_GATEWAY_PAGAMENTO.md` | Especificação completa e roadmap para integração de Gateway de Pagamento real |
| `test-e2e.js` | Suíte de testes ponta a ponta simulando todos os 8 passos do ciclo do cliente |
| `compilar_exe.bat` | Script Batch para compilar o executável Windows via PyInstaller |
| `.env.example` | Modelo das variáveis de ambiente |
| `setup-evolution.ps1` | Cria/configura a instância e o webhook |
| `setup-chatwoot.ps1` | Inicia os serviços do Chatwoot |
| `conectar-chatwoot.ps1` | Conecta a instância do WhatsApp ao Chatwoot |
| `gerar-qrcode.ps1` | Auxilia na conexão do WhatsApp |
| `test-webhook.ps1` | Envia um payload de teste ao n8n |

## Segurança

- Troque todas as chaves e senhas antes de usar em produção.
- Não versione `.env`, tokens, QR Codes ou dados de sessão.
- Não exponha as portas `8080` e `5678` publicamente sem autenticação e proxy seguro.
- Faça backup dos volumes Docker antes de atualizações (ou use a opção `[12]` do painel).
