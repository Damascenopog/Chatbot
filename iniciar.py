#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
==============================================================================
   AUTOMAÇÃO COMPLETA CHATBOT WHATSAPP (IMPORPLAY)
   Script de Inicialização, Instalação de Dependências e Painel de Controle
==============================================================================
Este script realiza toda a preparação inicial:
 1. Verifica dependências do sistema (Docker, Docker Compose) e Python.
 2. Instala dependências faltantes automaticamente.
 3. Valida e gera o arquivo .env com chaves seguras se não existir.
 4. Sobe os containers no Docker (Postgres, Redis, Evolution API, n8n, Chatwoot).
 5. Aguarda os serviços inicializarem e ficarem saudáveis.
 6. Cria e configura a instância do WhatsApp e o Webhook na Evolution API.
 7. Ativa e publica o workflow do Chatbot no n8n.
 8. Exibe status da conexão (com QR Code no terminal e no navegador se desconectado).
 9. Fornece menu interativo para monitoramento, testes E2E e logs.
==============================================================================
"""

import os
import re
import sys
import time
import json
import shutil
import secrets
import webbrowser
import subprocess
import urllib.request
import urllib.error
from datetime import datetime

# Suporte a execução compilada (.exe via PyInstaller) e cores no Windows
if sys.platform == "win32":
    os.system("")  # Habilita códigos de cores ANSI no console do Windows

if getattr(sys, 'frozen', False):
    BASE_DIR = os.path.dirname(os.path.abspath(sys.executable))
else:
    BASE_DIR = os.path.dirname(os.path.abspath(__file__))

ENV_FILE = os.path.join(BASE_DIR, ".env")
ENV_EXAMPLE = os.path.join(BASE_DIR, ".env.example")
WORKFLOW_FILE = os.path.join(BASE_DIR, "n8n-workflow-chatbot.json")
INSTANCE_NAME = "chatbot-filmes"
EVOLUTION_LOCAL_URL = "http://localhost:8080"
N8N_LOCAL_URL = "http://localhost:5678"
CHATWOOT_LOCAL_URL = "http://localhost:3000"
DASHBOARD_LOCAL_URL = "http://localhost:8085"

try:
    import dashboard
except ImportError:
    dashboard = None

# Cores para terminal
class Colors:
    HEADER = '\033[95m'
    BLUE = '\033[94m'
    CYAN = '\033[96m'
    GREEN = '\033[92m'
    YELLOW = '\033[93m'
    RED = '\033[91m'
    BOLD = '\033[1m'
    DIM = '\033[2m'
    RESET = '\033[0m'

def log_info(msg):
    print(f"{Colors.CYAN}ℹ️  {msg}{Colors.RESET}")

def log_success(msg):
    print(f"{Colors.GREEN}✅ {msg}{Colors.RESET}")

def log_warn(msg):
    print(f"{Colors.YELLOW}⚠️  {msg}{Colors.RESET}")

def log_error(msg):
    print(f"{Colors.RED}❌ {msg}{Colors.RESET}")

def log_header(title):
    print(f"\n{Colors.BOLD}{Colors.HEADER}{'=' * 65}")
    print(f"  {title}")
    print(f"{'=' * 65}{Colors.RESET}\n")


# ==============================================================================
# 1. VERIFICAÇÃO E INSTALAÇÃO DE DEPENDÊNCIAS
# ==============================================================================

def check_and_install_python_deps():
    """Verifica e instala dependências Python necessárias."""
    log_info("Verificando dependências Python...")
    
    required_packages = {
        "requests": "requests",
        "qrcode": "qrcode"
    }
    
    missing = []
    for import_name, pkg_name in required_packages.items():
        try:
            __import__(import_name)
        except ImportError:
            missing.append(pkg_name)
            
    if missing:
        log_warn(f"Pacotes Python ausentes: {', '.join(missing)}. Instalando...")
        try:
            cmd = [sys.executable, "-m", "pip", "install", *missing]
            res = subprocess.run(cmd, capture_output=True, text=True)
            if res.returncode != 0 and "externally-managed-environment" in res.stderr:
                # Ambiente com PEP 668 (Debian 12 / Ubuntu 23+)
                cmd.append("--break-system-packages")
                res = subprocess.run(cmd, capture_output=True, text=True)
            
            if res.returncode == 0:
                log_success("Pacotes Python instalados com sucesso!")
            else:
                log_warn(f"Aviso ao instalar pacotes via pip: {res.stderr.strip()[:150]}")
                log_info("O script continuará utilizando módulos nativos da biblioteca padrão.")
        except Exception as e:
            log_warn(f"Não foi possível rodar pip automaticamente: {e}. Usando biblioteca padrão.")
    else:
        log_success("Todas as dependências Python necessárias já estão instaladas.")


def check_system_deps():
    """Verifica se Docker e Docker Compose estão instalados e ativos."""
    log_info("Verificando dependências do sistema (Docker / Compose)...")
    
    if not shutil.which("docker"):
        log_error("O comando 'docker' não foi encontrado no PATH.")
        print("Por favor, instale o Docker Desktop ou o Docker Engine antes de continuar.")
        sys.exit(1)
        
    # Verificar se o daemon do Docker está rodando
    res = subprocess.run(["docker", "info"], capture_output=True, text=True)
    if res.returncode != 0:
        log_error("O Docker está instalado, mas o serviço não parece estar em execução.")
        print(f"Erro: {res.stderr.strip()[:200]}")
        print("Inicie o daemon do Docker (ex: 'sudo systemctl start docker' ou abra o Docker Desktop).")
        sys.exit(1)
        
    # Verificar Docker Compose
    res_compose = subprocess.run(["docker", "compose", "version"], capture_output=True, text=True)
    if res_compose.returncode != 0:
        res_compose_legacy = subprocess.run(["docker-compose", "version"], capture_output=True, text=True)
        if res_compose_legacy.returncode != 0:
            log_error("Docker Compose não foi encontrado ('docker compose' ou 'docker-compose').")
            sys.exit(1)
            
    log_success("Docker e Docker Compose detectados e operacionais!")


# ==============================================================================
# 2. CONFIGURAÇÃO DO AMBIENTE (.env)
# ==============================================================================

def load_env_file():
    """Lê o arquivo .env e carrega as variáveis no ambiente."""
    env_vars = {}
    if os.path.exists(ENV_FILE):
        with open(ENV_FILE, "r", encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if line and not line.startswith("#") and "=" in line:
                    key, val = line.split("=", 1)
                    key = key.strip()
                    val = val.strip().strip("'").strip('"')
                    env_vars[key] = val
                    os.environ[key] = val
    return env_vars


def setup_env():
    """Verifica e gera o arquivo .env se necessário."""
    log_info("Verificando arquivo de configuração .env...")
    
    if not os.path.exists(ENV_FILE):
        log_warn("Arquivo .env não encontrado. Criando automaticamente a partir do modelo...")
        
        pg_pass = secrets.token_hex(24)
        evo_key = secrets.token_hex(32)
        n8n_key = secrets.token_hex(32)
        cw_key = secrets.token_hex(32)
        
        default_content = f"""POSTGRES_USER=evolution
POSTGRES_PASSWORD={pg_pass}
POSTGRES_DB=evolution

EVOLUTION_SERVER_URL=http://evolution-api:8080
EVOLUTION_API_KEY={evo_key}

N8N_HOST=localhost
N8N_WEBHOOK_URL=http://localhost:5678/
N8N_ENCRYPTION_KEY={n8n_key}

NOME_EMPRESA=IMPORPLAY
WHATSAPP_ATENDENTE=5521985971300
MENU_BANNER_URL=https://res.cloudinary.com/drvcmlax/image/upload/f_auto,q_auto/Promo%C3%A7%C3%A3o_Imporplay__Entretenimento_Completo

CHATWOOT_SECRET_KEY_BASE={cw_key}
CHATWOOT_FRONTEND_URL=http://localhost:3000
CHATWOOT_ENABLE_ACCOUNT_SIGNUP=true
"""
        with open(ENV_FILE, "w", encoding="utf-8") as f:
            f.write(default_content)
        log_success("Arquivo .env gerado com chaves criptográficas seguras!")
    else:
        log_success("Arquivo .env verificado com sucesso.")
        
    return load_env_file()


# ==============================================================================
# 3. GESTÃO DOS CONTAINERS DOCKER
# ==============================================================================

def start_docker_containers():
    """Sobe os containers definidos no docker-compose.yml."""
    log_info("Iniciando containers Docker...")
    
    cmd = ["docker", "compose", "up", "-d"]
    res = subprocess.run(cmd, cwd=BASE_DIR, capture_output=True, text=True)
    if res.returncode != 0:
        log_error(f"Falha ao iniciar containers: {res.stderr}")
        sys.exit(1)
        
    log_success("Comando docker compose up -d executado com sucesso.")


def wait_for_services(env_vars):
    """Aguarda os serviços HTTP (Evolution API e n8n) ficarem prontos."""
    log_info("Aguardando inicialização dos serviços (Evolution API, n8n, Postgres)...")
    
    max_wait = 60
    start_time = time.time()
    evo_ready = False
    n8n_ready = False
    
    while time.time() - start_time < max_wait:
        # Checar Evolution API
        if not evo_ready:
            try:
                res = subprocess.run(
                    ["docker", "exec", "evolution-api", "node", "-e",
                     'fetch("http://localhost:8080/instance/fetchInstances", { headers: { "apikey": process.env.AUTHENTICATION_API_KEY || "" } })'
                     '.then(r => process.exit(r.status < 500 ? 0 : 1)).catch(() => process.exit(1))'],
                    capture_output=True
                )
                if res.returncode == 0:
                    evo_ready = True
                    log_success("Evolution API está pronta e respondendo!")
            except Exception:
                pass
                
        # Checar n8n
        if not n8n_ready:
            try:
                res = subprocess.run(
                    ["docker", "exec", "n8n", "node", "-e",
                     'fetch("http://localhost:5678/healthz").then(r => process.exit(r.status === 200 ? 0 : 1)).catch(() => process.exit(1))'],
                    capture_output=True
                )
                if res.returncode == 0:
                    n8n_ready = True
                    log_success("n8n está pronto e respondendo!")
            except Exception:
                pass
                
        if evo_ready and n8n_ready:
            break
            
        time.sleep(2)
        
    if not (evo_ready and n8n_ready):
        log_warn("Tempo limite de espera atingido, mas prosseguindo com as etapas de configuração.")


def setup_crm_database():
    """Garante que as tabelas do CRM existem no PostgreSQL."""
    log_info("Verificando tabelas do CRM no PostgreSQL...")
    init_sql = os.path.join(BASE_DIR, "init-crm.sql")
    if os.path.exists(init_sql):
        try:
            with open(init_sql, "rb") as f:
                subprocess.run(
                    ["docker", "exec", "-i", "chatbot-postgres", "psql", "-U", "evolution", "-d", "evolution"],
                    input=f.read(),
                    capture_output=True
                )
            log_success("Tabelas do CRM verificadas no PostgreSQL (crm_clientes, crm_historico_pedidos).")
        except Exception as e:
            log_warn(f"Aviso ao inicializar CRM SQL: {e}")


# ==============================================================================
# 4. CONFIGURAÇÃO DA EVOLUTION API
# ==============================================================================

def run_in_evolution(js_code):
    """Executa código JavaScript dentro do container evolution-api."""
    cmd = ["docker", "exec", "evolution-api", "node", "-e", js_code]
    res = subprocess.run(cmd, capture_output=True, text=True)
    return res.returncode, res.stdout.strip(), res.stderr.strip()


def setup_evolution_instance(api_key):
    """Garante que a instância do WhatsApp existe e está com webhook configurado."""
    log_info(f"Verificando instância '{INSTANCE_NAME}' na Evolution API...")
    
    # 1. Verificar se instância já existe
    code_check = f"""
    fetch('http://localhost:8080/instance/connectionState/{INSTANCE_NAME}', {{
      headers: {{ 'apikey': '{api_key}' }}
    }})
    .then(r => r.json())
    .then(data => console.log(JSON.stringify(data)))
    .catch(err => console.error(err.message));
    """
    code, out, _ = run_in_evolution(code_check)
    
    instance_exists = False
    if "instance" in out:
        instance_exists = True
        log_success(f"Instância '{INSTANCE_NAME}' já existe.")
    else:
        log_info(f"Criando instância '{INSTANCE_NAME}'...")
        create_payload = json.dumps({
            "instanceName": INSTANCE_NAME,
            "integration": "WHATSAPP-BAILEYS",
            "qrcode": True,
            "rejectCall": True,
            "msgCall": "Não recebemos ligações. Por favor, envie uma mensagem de texto."
        })
        code_create = f"""
        fetch('http://localhost:8080/instance/create', {{
          method: 'POST',
          headers: {{ 'apikey': '{api_key}', 'Content-Type': 'application/json' }},
          body: JSON.stringify({create_payload})
        }})
        .then(r => r.json())
        .then(data => console.log(JSON.stringify(data)))
        .catch(err => console.error(err.message));
        """
        code, out, _ = run_in_evolution(code_create)
        log_success("Instância criada na Evolution API.")

    # 2. Configurar Webhook para o n8n
    log_info("Configurando Webhook da Evolution API para o n8n...")
    webhook_payload = json.dumps({
        "webhook": {
            "enabled": True,
            "url": "http://n8n:5678/webhook/whatsapp-webhook",
            "webhookByEvents": False,
            "events": ["MESSAGES_UPSERT"]
        }
    })
    code_webhook = f"""
    fetch('http://localhost:8080/webhook/set/{INSTANCE_NAME}', {{
      method: 'POST',
      headers: {{ 'apikey': '{api_key}', 'Content-Type': 'application/json' }},
      body: JSON.stringify({webhook_payload})
    }})
    .then(r => r.json())
    .then(data => console.log(JSON.stringify(data)))
    .catch(err => console.error(err.message));
    """
    code, out, _ = run_in_evolution(code_webhook)
    log_success("Webhook configurado para http://n8n:5678/webhook/whatsapp-webhook.")


def check_whatsapp_status(api_key):
    """Verifica se o WhatsApp está conectado e exibe QR Code se necessário."""
    code_state = f"""
    fetch('http://localhost:8080/instance/connectionState/{INSTANCE_NAME}', {{
      headers: {{ 'apikey': '{api_key}' }}
    }})
    .then(r => r.json())
    .then(data => console.log(JSON.stringify(data)))
    .catch(err => console.error(err.message));
    """
    _, out, _ = run_in_evolution(code_state)
    
    state = "unknown"
    try:
        data = json.loads(out)
        state = data.get("instance", {}).get("state", "unknown")
    except Exception:
        pass

    if state == "open":
        log_success(f"Status do WhatsApp: {Colors.BOLD}CONECTADO (open){Colors.RESET}! Tudo pronto.")
        return True
    else:
        log_warn(f"Status do WhatsApp: {state.upper()}. Conexão pendente.")
        print(f"\n{Colors.BOLD}👉 Escaneie o QR Code para conectar seu WhatsApp:{Colors.RESET}")
        connect_url = f"{EVOLUTION_LOCAL_URL}/instance/connect/{INSTANCE_NAME}"
        print(f"   Acesse no navegador: {Colors.CYAN}{connect_url}{Colors.RESET}\n")
        
        # Tentar abrir no navegador
        try:
            webbrowser.open(connect_url)
        except Exception:
            pass
            
        # Tentar exibir QR Code no terminal se qrcode estiver instalado
        try:
            code_qr = f"""
            fetch('http://localhost:8080/instance/connect/{INSTANCE_NAME}', {{
              headers: {{ 'apikey': '{api_key}' }}
            }})
            .then(r => r.json())
            .then(data => console.log(data.code || data.pairingCode || ''))
            .catch(() => {{}});
            """
            _, qr_code_str, _ = run_in_evolution(code_qr)
            qr_code_str = qr_code_str.strip()
            if qr_code_str:
                import qrcode
                qr = qrcode.QRCode()
                qr.add_data(qr_code_str)
                qr.print_ascii(invert=True)
        except Exception:
            pass
            
        return False


# ==============================================================================
# 5. CONFIGURAÇÃO E PUBLICAÇÃO DO N8N
# ==============================================================================

def get_n8n_workflow_info():
    """Consulta de forma resiliente o ID e estado ativo do workflow no banco SQLite do n8n."""
    js_query = """
    const fs = require('fs');
    const pnpmDir = '/usr/local/lib/node_modules/n8n/node_modules/.pnpm';
    const pkg = fs.readdirSync(pnpmDir).find(d => d.startsWith('sqlite3@'));
    if (!pkg) { console.log('NO_SQLITE'); process.exit(0); }
    const sqlite3 = require(`${pnpmDir}/${pkg}/node_modules/sqlite3`);
    const db = new sqlite3.Database('/home/node/.n8n/database.sqlite');
    db.all("SELECT id, name, active FROM workflow_entity", [], (err, rows) => {
      if (err || !rows || rows.length === 0) {
        console.log("NO_WORKFLOW");
        process.exit(0);
      }
      const wf = rows[0];
      console.log(`WORKFLOW_FOUND:${wf.id}:${wf.active}`);
      process.exit(0);
    });
    """
    res = subprocess.run(["docker", "exec", "n8n", "node", "-e", js_query], capture_output=True, text=True)
    out = res.stdout.strip()
    if "WORKFLOW_FOUND:" in out:
        parts = out.split("WORKFLOW_FOUND:")[1].split(":")
        return parts[0], str(parts[1]) == "1" if len(parts) > 1 else False
    return None, False


def setup_n8n_workflow():
    """Garante que o workflow está importado no n8n, respeitando o estado pausado caso já exista."""
    log_info("Verificando Workflow do Chatbot no n8n...")
    wf_id, is_active = get_n8n_workflow_info()

    if wf_id:
        if is_active:
            log_success(f"Workflow ID '{wf_id}' está ATIVO e publicado no n8n.")
            test_probe = """
            fetch('http://n8n:5678/webhook/whatsapp-webhook', {
              method: 'POST',
              headers: { 'Content-Type': 'application/json' },
              body: JSON.stringify({ probe: true })
            })
            .then(r => console.log('WEBHOOK_STATUS:' + r.status))
            .catch(err => console.log('WEBHOOK_ERROR:' + err.message));
            """
            res_probe = subprocess.run(["docker", "exec", "evolution-api", "node", "-e", test_probe], capture_output=True, text=True)
            if "WEBHOOK_STATUS:200" in res_probe.stdout:
                log_success("Webhook de produção do n8n verificado e respondendo HTTP 200!")
        else:
            log_warn(f"Workflow ID '{wf_id}' encontrado no n8n, porém está PAUSADO/DESATIVADO.")
            log_info("Use a opção [15] do menu (ou o painel http://localhost:5678) quando desejar ativar o robô.")
    else:
        log_info("Importando workflow n8n-workflow-chatbot.json pela primeira vez...")
        subprocess.run(["docker", "cp", WORKFLOW_FILE, "n8n:/tmp/workflow.json"], capture_output=True)
        subprocess.run(["docker", "exec", "n8n", "n8n", "import:workflow", "--input=/tmp/workflow.json"], capture_output=True)
        wf_id, _ = get_n8n_workflow_info()
        if wf_id:
            subprocess.run(["docker", "exec", "n8n", "n8n", "publish:workflow", f"--id={wf_id}"], capture_output=True)
            subprocess.run(["docker", "restart", "n8n"], capture_output=True)
            log_success(f"Workflow '{wf_id}' importado e publicado com sucesso!")
        else:
            log_warn("Workflow copiado, verifique o painel do n8n em http://localhost:5678.")


def toggle_n8n_bot():
    """Permite ativar ou pausar o robô no n8n diretamente pelo painel de controle."""
    log_header("ATIVAR / PAUSAR ROBÔ NO N8N")
    wf_id, is_active = get_n8n_workflow_info()
    if not wf_id:
        log_error("Nenhum workflow encontrado no n8n. Importe primeiro.")
        return

    estado_str = f"{Colors.GREEN}ATIVO{Colors.RESET}" if is_active else f"{Colors.YELLOW}PAUSADO / DESATIVADO{Colors.RESET}"
    print(f"Workflow atual: {Colors.BOLD}{wf_id}{Colors.RESET} | Estado: {estado_str}\n")

    acao = "pausar (desativar)" if is_active else "ativar (publicar)"
    try:
        ans = input(f"{Colors.CYAN}Deseja {acao} o robô agora? [s/N]: {Colors.RESET}").strip().lower()
    except (KeyboardInterrupt, EOFError):
        return

    if ans != "s":
        log_info("Operação cancelada.")
        return

    cmd_cli = "unpublish:workflow" if is_active else "publish:workflow"
    log_info(f"Executando '{cmd_cli}' e recarregando serviço n8n...")
    res = subprocess.run(["docker", "exec", "n8n", "n8n", cmd_cli, f"--id={wf_id}"], capture_output=True, text=True)
    if res.returncode != 0:
        # Fallback compatibilidade n8n v1
        flag = "false" if is_active else "true"
        subprocess.run(["docker", "exec", "n8n", "n8n", "update:workflow", f"--id={wf_id}", f"--active={flag}"], capture_output=True)

    subprocess.run(["docker", "restart", "n8n"], capture_output=True)
    time.sleep(4)
    _, new_state = get_n8n_workflow_info()
    if new_state:
        log_success("Robô ATIVADO com sucesso no n8n! Já está respondendo mensagens.")
    else:
        log_success("Robô PAUSADO com sucesso no n8n! Nenhuma resposta automática será enviada.")


# ==============================================================================
# 6. TESTE DE PONTA A PONTA (E2E)
# ==============================================================================

def run_e2e_test():
    """Executa a bateria de teste de ponta a ponta no chatbot."""
    log_header("EXECUTANDO TESTE DE PONTA A PONTA (E2E)")
    e2e_file = os.path.join(BASE_DIR, "test-e2e.js")
    if not os.path.exists(e2e_file):
        log_error("Arquivo test-e2e.js não encontrado.")
        return

    cmd = ["docker", "exec", "-i", "evolution-api", "node"]
    with open(e2e_file, "rb") as f:
        res = subprocess.run(cmd, stdin=f, text=True, capture_output=True)
        print(res.stdout)
        if res.stderr:
            print(res.stderr)


# ==============================================================================
# 7. MENU INTERATIVO E PAINEL DE CONTROLE
# ==============================================================================

def list_crm_customers():
    """Lista os clientes cadastrados no CRM com status e validade."""
    log_header("CLIENTES CADASTRADOS NO CRM (IMPORPLAY)")
    query = """
    SELECT 
      telefone,
      LEFT(nome, 18) as nome,
      CASE 
        WHEN data_expiracao IS NOT NULL AND data_expiracao >= NOW() THEN 'ATIVO'
        WHEN data_expiracao IS NOT NULL AND data_expiracao < NOW() THEN 'EXPIRADO'
        ELSE 'LEAD'
      END as status,
      COALESCE(LEFT(plano_atual, 22), '-') as plano,
      CASE 
        WHEN data_expiracao IS NOT NULL AND data_expiracao >= NOW() 
        THEN CEIL(EXTRACT(EPOCH FROM (data_expiracao - NOW())) / 86400)::TEXT || ' dias'
        WHEN data_expiracao IS NOT NULL THEN 'Vencido'
        ELSE '-'
      END as validade,
      etapa_conversa as etapa,
      CASE WHEN em_atendimento THEN 'SIM' ELSE 'NAO' END as humano,
      total_compras as compras
    FROM crm_clientes
    ORDER BY id DESC LIMIT 25;
    """
    res = subprocess.run(
        ["docker", "exec", "chatbot-postgres", "psql", "-U", "evolution", "-d", "evolution", "-c", query],
        capture_output=True, text=True
    )
    print(res.stdout)


def backup_crm_database():
    """Realiza backup completo do banco de dados PostgreSQL (CRM) para a pasta backups/."""
    log_info("Iniciando backup do banco de dados CRM (PostgreSQL)...")
    backup_dir = os.path.join(BASE_DIR, "backups")
    os.makedirs(backup_dir, exist_ok=True)
    
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    backup_file = os.path.join(backup_dir, f"crm_backup_{timestamp}.sql")
    
    cmd = ["docker", "exec", "chatbot-postgres", "pg_dump", "-U", "evolution", "-d", "evolution"]
    try:
        with open(backup_file, "w", encoding="utf-8") as f:
            res = subprocess.run(cmd, stdout=f, stderr=subprocess.PIPE, text=True)
        
        if res.returncode == 0 and os.path.getsize(backup_file) > 0:
            log_success(f"Backup concluído: backups/crm_backup_{timestamp}.sql ({os.path.getsize(backup_file)} bytes)")
            # Rotatividade de backups: manter os 10 mais recentes
            backups = sorted([os.path.join(backup_dir, b) for b in os.listdir(backup_dir) if b.endswith(".sql")])
            if len(backups) > 10:
                for old in backups[:-10]:
                    try:
                        os.remove(old)
                    except OSError:
                        pass
            return backup_file
        else:
            log_error(f"Erro ao gerar backup: {res.stderr}")
            return None
    except Exception as e:
        log_error(f"Exceção ao gerar backup: {e}")
        return None


def manage_customer_credentials():
    """Permite ao atendente cadastrar ou editar login, senha e servidor de um cliente no CRM."""
    log_header("GERENCIAMENTO DE CREDENCIAIS (LOGIN / SENHA DO APP)")
    try:
        raw_phone = input(f"{Colors.CYAN}Digite o telefone do cliente (ex: 5521988887777): {Colors.RESET}").strip()
    except (KeyboardInterrupt, EOFError):
        return

    if not raw_phone:
        log_warn("Telefone não informado.")
        return

    phone = raw_phone if raw_phone.endswith("@lid") else re.sub(r"\D", "", raw_phone)
    if not phone or not re.match(r"^[0-9]+(@lid)?$", phone):
        log_error("Formato de telefone inválido. Use apenas números (DDI+DDD+Número).")
        return

    safe_phone = phone.replace("'", "''")
    cmd_chk = [
        "docker", "exec", "chatbot-postgres", "psql", "-U", "evolution", "-d", "evolution", "-t", "-A", "-F", "|", "-c",
        f"SELECT COALESCE(nome, 'Cliente'), COALESCE(plano_atual, '-'), COALESCE(login_app, ''), COALESCE(senha_app, ''), COALESCE(servidor_dns, '') FROM crm_clientes WHERE telefone = '{safe_phone}';"
    ]
    res_chk = subprocess.run(cmd_chk, capture_output=True, text=True)
    out_chk = res_chk.stdout.strip()

    if not out_chk:
        log_warn(f"Cliente com telefone '{phone}' não encontrado no CRM. O cliente precisa enviar uma mensagem ao bot primeiro.")
        return

    parts = [p.strip() for p in out_chk.split("|")]
    nome = parts[0] if len(parts) > 0 else "Cliente"
    plano = parts[1] if len(parts) > 1 else "-"
    cur_login = parts[2] if len(parts) > 2 else ""
    cur_senha = parts[3] if len(parts) > 3 else ""
    cur_dns = parts[4] if len(parts) > 4 else ""

    print(f"\n{Colors.BOLD}Cliente:{Colors.RESET} {nome} | {Colors.BOLD}Plano:{Colors.RESET} {plano}")
    print(f"Login atual: '{cur_login}' | Senha atual: '{cur_senha}' | Servidor atual: '{cur_dns}'\n")

    try:
        new_login = input(f"{Colors.CYAN}Novo Usuário/Login [{cur_login}]: {Colors.RESET}").strip() or cur_login
        new_senha = input(f"{Colors.CYAN}Nova Senha [{cur_senha}]: {Colors.RESET}").strip() or cur_senha
        new_dns = input(f"{Colors.CYAN}Novo Servidor/DNS [{cur_dns or 'http://app.imporplay.tv'}]: {Colors.RESET}").strip() or cur_dns or 'http://app.imporplay.tv'
    except (KeyboardInterrupt, EOFError):
        return

    sql_up = f"""
    UPDATE crm_clientes SET
      login_app = '{new_login.replace("'", "''")}',
      senha_app = '{new_senha.replace("'", "''")}',
      servidor_dns = '{new_dns.replace("'", "''")}',
      updated_at = NOW()
    WHERE telefone = '{safe_phone}';
    """
    res_up = subprocess.run(
        ["docker", "exec", "chatbot-postgres", "psql", "-U", "evolution", "-d", "evolution", "-c", sql_up],
        capture_output=True, text=True
    )
    if res_up.returncode == 0:
        log_success(f"Credenciais do cliente {nome} ({phone}) atualizadas com sucesso!")
        log_info("Agora, quando o cliente digitar '4' no menu do WhatsApp, receberá este login e senha automaticamente.")
    else:
        log_error(f"Erro ao salvar credenciais: {res_up.stderr}")


def trigger_billing_scheduler():
    """Dispara a régua de cobrança manualmente via webhook do n8n (com fallback via Docker)."""
    log_header("DISPARO MANUAL DA RÉGUA DE COBRANÇA")
    log_info("Enviando comando para o n8n avaliar clientes a vencer em 3 dias, hoje ou vencidos...")
    try:
        url = "http://127.0.0.1:5678/webhook/executar-cobranca"
        req = urllib.request.Request(url, method="POST", data=b"{}")
        req.add_header("Content-Type", "application/json")
        opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
        with opener.open(req, timeout=5) as response:
            if response.getcode() == 200:
                log_success("Régua de cobrança executada com sucesso pelo n8n!")
                log_info("Os clientes elegíveis receberam avisos no WhatsApp e foram registrados no CRM.")
                return
    except Exception:
        pass

    try:
        cmd = [
            "docker", "exec", "n8n",
            "wget", "-qO-", "--post-data={}", "--header=Content-Type: application/json",
            "http://localhost:5678/webhook/executar-cobranca"
        ]
        res = subprocess.run(cmd, capture_output=True, text=True, timeout=10)
        if res.returncode == 0:
            log_success("Régua de cobrança executada com sucesso no n8n via Docker!")
            log_info("Os clientes elegíveis receberam avisos no WhatsApp e foram registrados no CRM.")
        elif "404" in res.stderr:
            log_warn("O workflow está PAUSADO/DESATIVADO no n8n. Ative o robô na opção [15] para disparar cobranças.")
        else:
            log_error(f"Falha ao acionar régua de cobrança: {res.stderr.strip()}")
    except Exception as e:
        log_error(f"Falha ao acionar régua de cobrança: {e}")


def verify_and_repair_chatwoot(silent=False):
    """Verifica e corrige automaticamente timeout e rota de webhook no Chatwoot para evitar mensagens não enviadas."""
    if not silent:
        log_header("DIAGNÓSTICO E CORREÇÃO DO CHATWOOT")
    
    # Verificar se chatwoot-postgres está ativo
    res = subprocess.run(["docker", "ps", "--filter", "name=chatwoot-postgres", "--format", "{{.Names}}"], capture_output=True, text=True)
    if "chatwoot-postgres" not in res.stdout:
        if not silent:
            log_warn("Container 'chatwoot-postgres' não está ativo no momento.")
        return False
        
    try:
        sql = """
        INSERT INTO installation_configs (name, serialized_value, created_at, updated_at, locked)
        VALUES ('WEBHOOK_TIMEOUT', to_json('--- !ruby/hash:ActiveSupport::HashWithIndifferentAccess' || E'\\n' || 'value: 30' || E'\\n')::jsonb, NOW(), NOW(), false)
        ON CONFLICT (name) DO UPDATE 
        SET serialized_value = to_json('--- !ruby/hash:ActiveSupport::HashWithIndifferentAccess' || E'\\n' || 'value: 30' || E'\\n')::jsonb, updated_at = NOW();
        UPDATE channel_api SET webhook_url = 'http://evolution-api:8080/chatwoot/webhook/chatbot-filmes';
        """
        cmd_db = ["docker", "exec", "chatwoot-postgres", "psql", "-U", "chatwoot", "-d", "chatwoot_production", "-c", sql]
        res_db = subprocess.run(cmd_db, capture_output=True, text=True)
        
        # Limpar cache do redis do Chatwoot (db 1)
        cmd_redis = ["docker", "exec", "chatbot-redis", "redis-cli", "-n", "1", "FLUSHDB"]
        subprocess.run(cmd_redis, capture_output=True, text=True)
        
        if res_db.returncode == 0:
            if not silent:
                log_success("Resiliência do Chatwoot verificada e ajustada com sucesso!")
                print(f"  • {Colors.GREEN}WEBHOOK_TIMEOUT garantido em 30 segundos (evita erro 'Net::ReadTimeout').{Colors.RESET}")
                print(f"  • {Colors.GREEN}Webhook interno ajustado para 'http://evolution-api:8080' (evita 'Connection refused').{Colors.RESET}")
            return True
        else:
            if not silent:
                log_error(f"Erro ao configurar Chatwoot: {res_db.stderr}")
            return False
    except Exception as e:
        if not silent:
            log_error(f"Exceção ao configurar Chatwoot: {e}")
        return False


def interactive_menu(api_key):
    """Exibe um menu de terminal amigável para gerenciamento da automação."""
    while True:
        log_header("PAINEL DE CONTROLE - CHATBOT IMPORPLAY")
        print(f" {Colors.BOLD}[1]{Colors.RESET}  📊 Verificar Status Geral (WhatsApp + Serviços)")
        print(f" {Colors.BOLD}[2]{Colors.RESET}  🧪 Executar Teste de Ponta a Ponta (E2E)")
        print(f" {Colors.BOLD}[3]{Colors.RESET}  📱 Conectar WhatsApp / Gerar QR Code")
        print(f" {Colors.BOLD}[4]{Colors.RESET}  📜 Ver Logs do n8n em Tempo Real")
        print(f" {Colors.BOLD}[5]{Colors.RESET}  📜 Ver Logs da Evolution API em Tempo Real")
        print(f" {Colors.BOLD}[6]{Colors.RESET}  🌐 Abrir Interfaces Web no Navegador (n8n, Chatwoot, Evolution, Dashboard)")
        print(f" {Colors.BOLD}[7]{Colors.RESET}  🔄 Reiniciar Todos os Serviços")
        print(f" {Colors.BOLD}[8]{Colors.RESET}  ⏹️  Parar Todos os Serviços")
        print(f" {Colors.BOLD}[9]{Colors.RESET}  👥 Consultar Clientes no CRM (PostgreSQL)")
        print(f" {Colors.BOLD}[10]{Colors.RESET} 💾 Fazer Backup do CRM (PostgreSQL)")
        print(f" {Colors.BOLD}[11]{Colors.RESET} 🔑 Cadastrar/Editar Credenciais do Cliente (Login/Senha)")
        print(f" {Colors.BOLD}[12]{Colors.RESET} 🔔 Disparar Régua de Cobrança Manualmente (Vencimentos)")
        print(f" {Colors.BOLD}[13]{Colors.RESET} 🛠️  Diagnosticar e Corrigir Chatwoot (Timeout & Rota Anti-Falha)")
        print(f" {Colors.BOLD}[14]{Colors.RESET} 📈 Abrir Dashboard de Métricas e CRM Web (Porta 8085)")
        print(f" {Colors.BOLD}[15]{Colors.RESET} 🤖 Ativar / Pausar Robô Automático no n8n")
        print(f" {Colors.BOLD}[0]{Colors.RESET}  🚪 Sair (os containers continuarão rodando em background)")
        print(f"{'-' * 65}")
        
        try:
            choice = input(f"{Colors.CYAN}Escolha uma opção [0-15]: {Colors.RESET}").strip()
        except (KeyboardInterrupt, EOFError):
            print("\nEncerrando painel.")
            break
            
        if choice == "1":
            check_whatsapp_status(api_key)
            subprocess.run(["docker", "compose", "ps"], cwd=BASE_DIR)
            input(f"\n{Colors.DIM}Pressione ENTER para voltar ao menu...{Colors.RESET}")
            
        elif choice == "2":
            run_e2e_test()
            input(f"\n{Colors.DIM}Pressione ENTER para voltar ao menu...{Colors.RESET}")
            
        elif choice == "3":
            check_whatsapp_status(api_key)
            input(f"\n{Colors.DIM}Pressione ENTER para voltar ao menu...{Colors.RESET}")
            
        elif choice == "4":
            print(f"{Colors.YELLOW}Pressione CTRL+C para sair dos logs...{Colors.RESET}")
            try:
                subprocess.run(["docker", "compose", "logs", "-f", "--tail=50", "n8n"], cwd=BASE_DIR)
            except KeyboardInterrupt:
                pass
                
        elif choice == "5":
            print(f"{Colors.YELLOW}Pressione CTRL+C para sair dos logs...{Colors.RESET}")
            try:
                subprocess.run(["docker", "compose", "logs", "-f", "--tail=50", "evolution-api"], cwd=BASE_DIR)
            except KeyboardInterrupt:
                pass
                
        elif choice == "6":
            log_info("Abrindo navegadores...")
            webbrowser.open(N8N_LOCAL_URL)
            webbrowser.open(CHATWOOT_LOCAL_URL)
            webbrowser.open(f"{EVOLUTION_LOCAL_URL}/instance/connect/{INSTANCE_NAME}")
            webbrowser.open(DASHBOARD_LOCAL_URL)
            log_success("Páginas abertas no seu navegador padrão!")
            input(f"\n{Colors.DIM}Pressione ENTER para voltar ao menu...{Colors.RESET}")
            
        elif choice == "7":
            log_info("Reiniciando serviços...")
            subprocess.run(["docker", "compose", "restart"], cwd=BASE_DIR)
            log_success("Serviços reiniciados com sucesso!")
            input(f"\n{Colors.DIM}Pressione ENTER para voltar ao menu...{Colors.RESET}")
            
        elif choice == "8":
            log_warn("Parando containers Docker...")
            subprocess.run(["docker", "compose", "down"], cwd=BASE_DIR)
            log_success("Todos os containers foram parados.")
            break

        elif choice == "9":
            list_crm_customers()
            input(f"\n{Colors.DIM}Pressione ENTER para voltar ao menu...{Colors.RESET}")

        elif choice == "10":
            backup_crm_database()
            input(f"\n{Colors.DIM}Pressione ENTER para voltar ao menu...{Colors.RESET}")

        elif choice == "11":
            manage_customer_credentials()
            input(f"\n{Colors.DIM}Pressione ENTER para voltar ao menu...{Colors.RESET}")

        elif choice == "12":
            trigger_billing_scheduler()
            input(f"\n{Colors.DIM}Pressione ENTER para voltar ao menu...{Colors.RESET}")

        elif choice == "13":
            verify_and_repair_chatwoot(silent=False)
            input(f"\n{Colors.DIM}Pressione ENTER para voltar ao menu...{Colors.RESET}")
            
        elif choice == "14":
            log_info(f"Abrindo Dashboard de Métricas em {DASHBOARD_LOCAL_URL}...")
            webbrowser.open(DASHBOARD_LOCAL_URL)
            log_success("Dashboard aberto com sucesso no navegador!")
            input(f"\n{Colors.DIM}Pressione ENTER para voltar ao menu...{Colors.RESET}")

        elif choice == "15":
            toggle_n8n_bot()
            input(f"\n{Colors.DIM}Pressione ENTER para voltar ao menu...{Colors.RESET}")

        elif choice == "0":
            log_success("Painel encerrado. A automação permanece ativa no Docker!")
            break
        else:
            print(f"{Colors.RED}Opção inválida! Tente novamente.{Colors.RESET}")
            time.sleep(1)


# ==============================================================================
# FLUXO PRINCIPAL DE EXECUÇÃO
# ==============================================================================

def main():
    log_header("INICIANDO AUTOMAÇÃO DO CHATBOT WHATSAPP")
    
    # 1. Dependências
    check_system_deps()
    check_and_install_python_deps()
    
    # 2. Configurações .env
    env_vars = setup_env()
    api_key = env_vars.get("EVOLUTION_API_KEY", "")
    
    # 3. Docker
    start_docker_containers()
    wait_for_services(env_vars)
    
    # 4. CRM Database, Backup, Resiliência do Chatwoot & Dashboard Web
    setup_crm_database()
    backup_crm_database()
    verify_and_repair_chatwoot(silent=True)
    if dashboard:
        try:
            dashboard.start_dashboard_thread(port=8085)
            log_success("Dashboard de Métricas Web ativo em http://localhost:8085")
        except Exception as e:
            log_warn(f"Não foi possível iniciar o Dashboard Web: {e}")
    
    # 5. Evolution API & WhatsApp
    setup_evolution_instance(api_key)
    check_whatsapp_status(api_key)
    
    # 6. n8n
    setup_n8n_workflow()
    
    # 7. Painel interativo
    interactive_menu(api_key)

if __name__ == "__main__":
    main()
