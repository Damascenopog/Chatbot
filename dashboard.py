#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
==============================================================================
DASHBOARD DE MÉTRICAS E INTELIGÊNCIA DE NEGÓCIOS - CHATBOT IMPORPLAY
==============================================================================
Servidor Web e API REST embutido (porta 8085) para acompanhamento em tempo real
de faturamento, MRR, Churn, Conversão de Leads, Status de Serviços e Vencimentos.
==============================================================================
"""

import os
import re
import sys
import json
import urllib.request
import subprocess
import threading
from http.server import HTTPServer, BaseHTTPRequestHandler
from socketserver import ThreadingMixIn
from datetime import datetime

DASHBOARD_HOST = os.environ.get("DASHBOARD_HOST", "127.0.0.1")
DASHBOARD_PORT = int(os.environ.get("DASHBOARD_PORT", 8085))

if getattr(sys, "frozen", False):
    BASE_DIR = os.path.dirname(os.path.abspath(sys.executable))
else:
    BASE_DIR = os.path.dirname(os.path.abspath(__file__))


class ThreadedHTTPServer(ThreadingMixIn, HTTPServer):
    """Servidor HTTP multi-thread para suporte a requisições simultâneas."""
    daemon_threads = True
    allow_reuse_address = True


def _load_api_key():
    """Carrega EVOLUTION_API_KEY do ambiente ou do arquivo .env."""
    key = os.environ.get("EVOLUTION_API_KEY", "")
    if key:
        return key
    env_path = os.path.join(BASE_DIR, ".env")
    if os.path.exists(env_path):
        try:
            with open(env_path, "r", encoding="utf-8") as f:
                for line in f:
                    line = line.strip()
                    if line.startswith("EVOLUTION_API_KEY="):
                        return line.split("=", 1)[1].strip().strip("'").strip('"')
        except OSError:
            pass
    return ""


def query_db(sql):
    """Executa consulta SQL no container PostgreSQL e retorna matriz de strings."""
    cmd = [
        "docker", "exec", "chatbot-postgres",
        "psql", "-U", "evolution", "-d", "evolution",
        "-t", "-A", "-F", "|", "-q", "-c", sql
    ]
    try:
        res = subprocess.run(cmd, capture_output=True, text=True, timeout=8)
        if res.returncode != 0:
            return None
        lines = [line.strip() for line in res.stdout.strip().split("\n") if line.strip()]
        return [line.split("|") for line in lines]
    except Exception as e:
        print(f"[Dashboard DB Error] {e}")
        return None


def get_services_status():
    """Obtém o estado real do PostgreSQL, WhatsApp (Evolution API) e Workflow n8n."""
    status = {
        "postgres": False,
        "whatsapp": "close",
        "n8n_bot_active": False
    }

    # 1. WhatsApp connection state
    api_key = _load_api_key()
    if api_key:
        try:
            req = urllib.request.Request(
                "http://127.0.0.1:8080/instance/connectionState/chatbot-filmes",
                headers={"apikey": api_key}
            )
            opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
            with opener.open(req, timeout=3) as res:
                body = json.loads(res.read().decode("utf-8"))
                status["whatsapp"] = body.get("instance", {}).get("state", "close")
        except Exception:
            pass

    # 2. n8n workflow active state
    js_check = (
        "const fs=require('fs'),p='/usr/local/lib/node_modules/n8n/node_modules/.pnpm';"
        "const pkg=fs.readdirSync(p).find(d=>d.startsWith('sqlite3@'));"
        "const sqlite3=require(p+'/'+pkg+'/node_modules/sqlite3');"
        "const db=new sqlite3.Database('/home/node/.n8n/database.sqlite');"
        "db.get('SELECT active FROM workflow_entity LIMIT 1',[],(e,r)=>{"
        "console.log(r&&Number(r.active)===1?'ACTIVE':'PAUSED');process.exit(0);});"
    )
    try:
        res_n8n = subprocess.run(
            ["docker", "exec", "n8n", "node", "-e", js_check],
            capture_output=True, text=True, timeout=4
        )
        status["n8n_bot_active"] = "ACTIVE" in res_n8n.stdout
    except Exception:
        pass

    return status


def get_metrics_data():
    """Calcula e agrega todas as métricas financeiras, de funil e operacionais do CRM."""
    services = get_services_status()
    data = {
        "timestamp": datetime.now().strftime("%d/%m/%Y %H:%M:%S"),
        "services": services,
        "kpis": {},
        "planos": [],
        "pagamentos": [],
        "proximos_vencimentos": [],
        "ultimos_pedidos": []
    }

    # Sincroniza registros expirados para consistência da coluna status
    query_db("""
    UPDATE crm_clientes
    SET status = 'expirado', updated_at = NOW()
    WHERE status = 'ativo' AND data_expiracao IS NOT NULL AND data_expiracao < NOW();
    """)

    # 1. Totais do CRM baseados na validade real (tempo real)
    crm_totais = query_db("""
    SELECT count(*),
           count(*) FILTER (WHERE data_expiracao IS NOT NULL AND data_expiracao >= NOW() AND plano_atual IS NOT NULL AND plano_atual <> ''),
           count(*) FILTER (WHERE data_expiracao IS NULL OR plano_atual IS NULL OR plano_atual = ''),
           count(*) FILTER (WHERE data_expiracao IS NOT NULL AND data_expiracao < NOW() AND plano_atual IS NOT NULL AND plano_atual <> ''),
           count(*) FILTER (WHERE em_atendimento = true),
           count(*) FILTER (WHERE total_compras > 0),
           count(*) FILTER (WHERE total_compras >= 2)
    FROM crm_clientes;
    """)

    if crm_totais is not None:
        services["postgres"] = True

    total_clientes = 0
    ativos = 0
    leads = 0
    expirados = 0
    em_atendimento = 0
    compradores = 0
    recompra = 0

    if crm_totais and len(crm_totais[0]) >= 7:
        r = crm_totais[0]
        total_clientes = int(r[0] or 0)
        ativos = int(r[1] or 0)
        leads = int(r[2] or 0)
        expirados = int(r[3] or 0)
        em_atendimento = int(r[4] or 0)
        compradores = int(r[5] or 0)
        recompra = int(r[6] or 0)

    # 2. Financeiro (Histórico de Pedidos Concluídos)
    fin = query_db("""
    SELECT coalesce(sum(valor), 0),
           coalesce(sum(valor) FILTER (WHERE data_pedido >= NOW() - INTERVAL '30 days'), 0),
           count(*),
           coalesce(avg(valor), 0)
    FROM crm_historico_pedidos WHERE status = 'concluido';
    """)

    faturamento_total = 0.0
    faturamento_30d = 0.0
    total_pedidos = 0
    ticket_medio = 0.0

    if fin and len(fin[0]) >= 4:
        faturamento_total = float(fin[0][0] or 0.0)
        faturamento_30d = float(fin[0][1] or 0.0)
        total_pedidos = int(fin[0][2] or 0)
        ticket_medio = float(fin[0][3] or 0.0)

    # 3. MRR Estimado (apenas assinaturas com data_expiracao vigente >= NOW())
    mrr_query = query_db("""
    SELECT COALESCE(SUM(
      CASE
        WHEN plano_atual LIKE '%Família%' OR plano_atual LIKE '%Familia%' THEN 30.00
        WHEN plano_atual LIKE '%Solteiro%' THEN 25.00
        WHEN plano_atual LIKE '%14 Dias%' THEN 30.00
        WHEN plano_atual LIKE '%Diário%' OR plano_atual LIKE '%Diario%' THEN 2.00
        ELSE 25.00
      END
    ), 0)
    FROM crm_clientes
    WHERE data_expiracao IS NOT NULL
      AND data_expiracao >= NOW()
      AND plano_atual IS NOT NULL
      AND plano_atual <> '';
    """)
    mrr_estimado = float(mrr_query[0][0]) if mrr_query and mrr_query[0] else 0.0

    # Cálculos derivados
    taxa_conversao = (compradores / total_clientes * 100) if total_clientes > 0 else 0.0
    taxa_churn = (expirados / compradores * 100) if compradores > 0 else 0.0
    taxa_retencao = (recompra / compradores * 100) if compradores > 0 else 0.0

    data["kpis"] = {
        "mrr_estimado": round(mrr_estimado, 2),
        "faturamento_total": round(faturamento_total, 2),
        "faturamento_30d": round(faturamento_30d, 2),
        "total_pedidos": total_pedidos,
        "ticket_medio": round(ticket_medio, 2),
        "total_clientes": total_clientes,
        "clientes_ativos": ativos,
        "clientes_leads": leads,
        "clientes_expirados": expirados,
        "em_atendimento": em_atendimento,
        "taxa_conversao": round(taxa_conversao, 1),
        "taxa_churn": round(taxa_churn, 1),
        "taxa_retencao": round(taxa_retencao, 1)
    }

    # 4. Distribuição de Planos Ativos Vigentes
    planos_rows = query_db("""
    SELECT plano_atual as plano, COUNT(*) as qtd
    FROM crm_clientes
    WHERE data_expiracao IS NOT NULL
      AND data_expiracao >= NOW()
      AND plano_atual IS NOT NULL
      AND plano_atual <> ''
    GROUP BY plano_atual ORDER BY qtd DESC;
    """) or []
    data["planos"] = [{"plano": r[0], "qtd": int(r[1])} for r in planos_rows if len(r) >= 2]

    # 5. Distribuição de Formas de Pagamento
    pag_rows = query_db("""
    SELECT COALESCE(forma_pagamento, 'Outros') as forma, COUNT(*) as qtd
    FROM crm_historico_pedidos
    WHERE status = 'concluido'
    GROUP BY forma_pagamento ORDER BY qtd DESC;
    """) or []
    data["pagamentos"] = [{"forma": r[0], "qtd": int(r[1])} for r in pag_rows if len(r) >= 2]

    # 6. Próximos Vencimentos (Top 10 clientes com plano registrado)
    venc_rows = query_db("""
    SELECT
      telefone,
      COALESCE(NULLIF(nome, ''), 'Cliente'),
      plano_atual,
      TO_CHAR(data_expiracao, 'DD/MM/YYYY') as data_fmt,
      CEIL(EXTRACT(EPOCH FROM (data_expiracao - NOW())) / 86400) as dias_restantes,
      CASE WHEN data_expiracao >= NOW() THEN 'ativo' ELSE 'expirado' END as status_real,
      COALESCE(TO_CHAR(ultimo_aviso_cobranca, 'DD/MM'), 'Nunca') as aviso
    FROM crm_clientes
    WHERE data_expiracao IS NOT NULL
      AND plano_atual IS NOT NULL
      AND plano_atual <> ''
    ORDER BY data_expiracao ASC
    LIMIT 10;
    """) or []
    data["proximos_vencimentos"] = [
        {
            "telefone": r[0],
            "nome": r[1] or "Cliente",
            "plano": r[2],
            "data_exp": r[3],
            "dias_restantes": int(float(r[4])) if r[4] else 0,
            "status": r[5],
            "ultimo_aviso": r[6]
        }
        for r in venc_rows if len(r) >= 7
    ]

    # 7. Últimos Pedidos (Top 5)
    pedidos_rows = query_db("""
    SELECT id, telefone, plano, coalesce(valor, 0), coalesce(forma_pagamento, 'N/D'), TO_CHAR(data_pedido, 'DD/MM/YYYY HH24:MI')
    FROM crm_historico_pedidos
    ORDER BY id DESC LIMIT 5;
    """) or []
    data["ultimos_pedidos"] = [
        {
            "id": r[0],
            "telefone": r[1],
            "plano": r[2],
            "valor": float(r[3]),
            "forma_pagamento": r[4],
            "data": r[5]
        }
        for r in pedidos_rows if len(r) >= 6
    ]

    return data


def trigger_billing_action():
    """Chama o webhook do n8n para executar a régua de cobrança."""
    try:
        url = "http://127.0.0.1:5678/webhook/executar-cobranca"
        req = urllib.request.Request(url, method="POST", data=b"{}")
        req.add_header("Content-Type", "application/json")
        opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
        with opener.open(req, timeout=4) as response:
            if response.getcode() == 200:
                return {"success": True, "message": "Régua de cobrança executada com sucesso pelo n8n!"}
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
            return {"success": True, "message": "Régua de cobrança executada com sucesso no n8n via Docker!"}
        if "404" in res.stderr:
            return {"success": False, "message": "O workflow está pausado/desativado no n8n. Ative-o para disparar o webhook."}
        return {"success": False, "message": f"Erro no comando n8n: {res.stderr.strip()}"}
    except Exception as e:
        return {"success": False, "message": f"Erro ao disparar régua de cobrança: {e}"}


def trigger_backup_action():
    """Gera backup do banco de dados CRM em backups/ com retenção dos 10 mais recentes."""
    try:
        backup_dir = os.path.join(BASE_DIR, "backups")
        os.makedirs(backup_dir, exist_ok=True)
        ts = datetime.now().strftime("%Y%m%d_%H%M%S")
        backup_file = os.path.join(backup_dir, f"crm_backup_{ts}.sql")
        cmd = ["docker", "exec", "chatbot-postgres", "pg_dump", "-U", "evolution", "-d", "evolution"]
        with open(backup_file, "w", encoding="utf-8") as f:
            res = subprocess.run(cmd, stdout=f, stderr=subprocess.PIPE, text=True, timeout=30)
        if res.returncode == 0 and os.path.getsize(backup_file) > 0:
            backups = sorted([os.path.join(backup_dir, b) for b in os.listdir(backup_dir) if b.endswith(".sql")])
            if len(backups) > 10:
                for old in backups[:-10]:
                    try:
                        os.remove(old)
                    except OSError:
                        pass
            return {"success": True, "message": f"Backup gerado com sucesso: crm_backup_{ts}.sql ({os.path.getsize(backup_file)} bytes)"}
        return {"success": False, "message": f"Erro ao gerar backup: {res.stderr}"}
    except Exception as e:
        return {"success": False, "message": f"Exceção ao gerar backup: {e}"}


# ==============================================================================
# INTERFACE HTML MODERNA (TAILWIND + CHART.JS) — HARDENED CONTRA DOM XSS
# ==============================================================================

HTML_TEMPLATE = """<!DOCTYPE html>
<html lang="pt-BR">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>IMPORPLAY • Dashboard de Inteligência & CRM</title>
  <script src="https://cdn.tailwindcss.com"></script>
  <script src="https://cdn.jsdelivr.net/npm/chart.js"></script>
  <link rel="stylesheet" href="https://cdnjs.cloudflare.com/ajax/libs/font-awesome/6.4.0/css/all.min.css">
  <style>
    @import url('https://fonts.googleapis.com/css2?family=Plus+Jakarta+Sans:wght@400;500;600;700;800&display=swap');
    body { font-family: 'Plus Jakarta Sans', sans-serif; background-color: #0b0f19; color: #f3f4f6; }
    .glass-card { background: rgba(17, 24, 39, 0.7); backdrop-filter: blur(12px); border: 1px solid rgba(255, 255, 255, 0.07); }
    .glow-cyan { box-shadow: 0 0 20px -5px rgba(6, 182, 212, 0.3); }
    .custom-scroll::-webkit-scrollbar { width: 6px; }
    .custom-scroll::-webkit-scrollbar-thumb { background: #1f2937; border-radius: 4px; }
  </style>
</head>
<body class="min-h-screen flex flex-col">

  <!-- TOPBAR -->
  <header class="glass-card sticky top-0 z-50 border-b border-gray-800 px-6 py-4">
    <div class="max-w-7xl mx-auto flex flex-wrap justify-between items-center gap-4">
      <div class="flex items-center space-x-3">
        <div class="w-10 h-10 rounded-xl bg-gradient-to-tr from-cyan-500 to-indigo-600 flex items-center justify-center font-black text-white shadow-lg shadow-cyan-500/20 text-lg">
          IP
        </div>
        <div>
          <h1 class="text-xl font-bold tracking-tight bg-gradient-to-r from-white via-gray-200 to-cyan-400 bg-clip-text text-transparent">
            IMPORPLAY CRM
          </h1>
          <p class="text-xs text-gray-400">Inteligência de Vendas, Assinaturas e Cobrança</p>
        </div>
      </div>

      <!-- Quick Action Buttons -->
      <div class="flex items-center space-x-3">
        <button onclick="triggerAction('trigger-billing')" id="btnBilling" class="px-3.5 py-2 rounded-lg bg-cyan-600/20 hover:bg-cyan-600/30 text-cyan-400 border border-cyan-500/30 text-xs font-semibold flex items-center gap-2 transition duration-200">
          <i class="fa-solid fa-bell"></i> Disparar Cobrança Agora
        </button>
        <button onclick="triggerAction('backup')" id="btnBackup" class="px-3.5 py-2 rounded-lg bg-gray-800 hover:bg-gray-700 text-gray-300 border border-gray-700 text-xs font-semibold flex items-center gap-2 transition duration-200">
          <i class="fa-solid fa-database"></i> Backup CRM
        </button>
        <button onclick="fetchMetrics()" class="p-2 rounded-lg bg-gray-800 hover:bg-gray-700 text-gray-400 hover:text-white transition" title="Atualizar Dados">
          <i class="fa-solid fa-rotate" id="refreshIcon"></i>
        </button>
      </div>
    </div>
  </header>

  <!-- NOTIFICATION TOAST -->
  <div id="toast" class="fixed bottom-5 right-5 z-50 transform transition-all duration-300 translate-y-20 opacity-0 pointer-events-none">
    <div class="px-4 py-3 rounded-xl shadow-2xl flex items-center space-x-3 text-sm font-medium glass-card" id="toastBox">
      <i id="toastIcon" class="fa-solid fa-circle-check text-emerald-400 text-lg"></i>
      <span id="toastMsg" class="text-gray-200">Ação executada com sucesso!</span>
    </div>
  </div>

  <!-- MAIN CONTAINER -->
  <main class="flex-1 max-w-7xl w-full mx-auto p-6 space-y-6">

    <!-- STATUS BAR DINÂMICA -->
    <div class="flex flex-wrap items-center justify-between gap-2 text-xs text-gray-400 px-1">
      <div class="flex flex-wrap items-center gap-4">
        <span class="flex items-center gap-1.5"><span id="dotPg" class="w-2 h-2 rounded-full bg-emerald-500"></span> <span id="lblPg">PostgreSQL</span></span>
        <span class="flex items-center gap-1.5"><span id="dotN8n" class="w-2 h-2 rounded-full bg-amber-500"></span> <span id="lblN8n">n8n Bot</span></span>
        <span class="flex items-center gap-1.5"><span id="dotWpp" class="w-2 h-2 rounded-full bg-gray-500"></span> <span id="lblWpp">WhatsApp</span></span>
      </div>
      <div>Última atualização: <span id="lastUpdate" class="text-gray-300 font-mono">--:--:--</span></div>
    </div>

    <!-- 6 KPI CARDS -->
    <div class="grid grid-cols-2 md:grid-cols-3 lg:grid-cols-6 gap-4">

      <!-- MRR -->
      <div class="glass-card rounded-2xl p-4 relative overflow-hidden glow-cyan">
        <div class="text-xs font-medium text-cyan-400 uppercase tracking-wider mb-1 flex items-center justify-between">
          <span>MRR Estimado</span>
          <i class="fa-solid fa-repeat text-cyan-400/40"></i>
        </div>
        <div class="text-2xl font-extrabold text-white" id="kpiMrr">R$ 0,00</div>
        <div class="text-[11px] text-gray-400 mt-1">Recorrência Mensal Ativa</div>
      </div>

      <!-- Faturamento Total -->
      <div class="glass-card rounded-2xl p-4 relative overflow-hidden">
        <div class="text-xs font-medium text-emerald-400 uppercase tracking-wider mb-1 flex items-center justify-between">
          <span>Faturamento</span>
          <i class="fa-solid fa-wallet text-emerald-400/40"></i>
        </div>
        <div class="text-2xl font-extrabold text-white" id="kpiFaturamento">R$ 0,00</div>
        <div class="text-[11px] text-gray-400 mt-1"><span id="kpiFat30d" class="text-emerald-400 font-semibold">R$ 0,00</span> nos últimos 30d</div>
      </div>

      <!-- Clientes Ativos -->
      <div class="glass-card rounded-2xl p-4 relative overflow-hidden">
        <div class="text-xs font-medium text-indigo-400 uppercase tracking-wider mb-1 flex items-center justify-between">
          <span>Assinantes</span>
          <i class="fa-solid fa-circle-check text-indigo-400/40"></i>
        </div>
        <div class="text-2xl font-extrabold text-white" id="kpiAtivos">0</div>
        <div class="text-[11px] text-gray-400 mt-1">De <span id="kpiTotalClientes" class="font-bold">0</span> contatos (<span id="kpiLeads">0</span> leads)</div>
      </div>

      <!-- Conversão de Leads -->
      <div class="glass-card rounded-2xl p-4 relative overflow-hidden">
        <div class="text-xs font-medium text-purple-400 uppercase tracking-wider mb-1 flex items-center justify-between">
          <span>Conversão</span>
          <i class="fa-solid fa-chart-line text-purple-400/40"></i>
        </div>
        <div class="text-2xl font-extrabold text-white" id="kpiConversao">0.0%</div>
        <div class="text-[11px] text-gray-400 mt-1">Ticket médio: <span id="kpiTicket" class="text-purple-300 font-semibold">R$ 0,00</span></div>
      </div>

      <!-- Taxa de Churn -->
      <div class="glass-card rounded-2xl p-4 relative overflow-hidden">
        <div class="text-xs font-medium text-amber-400 uppercase tracking-wider mb-1 flex items-center justify-between">
          <span>Taxa Churn</span>
          <i class="fa-solid fa-user-xmark text-amber-400/40"></i>
        </div>
        <div class="text-2xl font-extrabold text-white" id="kpiChurn">0.0%</div>
        <div class="text-[11px] text-gray-400 mt-1"><span id="kpiExpirados">0</span> expirados • Retenção <span id="kpiRetencao">0%</span></div>
      </div>

      <!-- Em Atendimento Humano -->
      <div class="glass-card rounded-2xl p-4 relative overflow-hidden">
        <div class="text-xs font-medium text-pink-400 uppercase tracking-wider mb-1 flex items-center justify-between">
          <span>Atendimento</span>
          <i class="fa-solid fa-headset text-pink-400/40"></i>
        </div>
        <div class="text-2xl font-extrabold text-white" id="kpiHumano">0</div>
        <div class="text-[11px] text-gray-400 mt-1">Modo Humano no Chatwoot</div>
      </div>

    </div>

    <!-- CHARTS GRID -->
    <div class="grid grid-cols-1 lg:grid-cols-2 gap-6">

      <!-- Gráfico Planos -->
      <div class="glass-card rounded-2xl p-6">
        <div class="flex items-center justify-between mb-4">
          <h2 class="text-sm font-bold uppercase tracking-wider text-gray-200 flex items-center gap-2">
            <i class="fa-solid fa-tv text-cyan-400"></i> Distribuição por Plano Ativo
          </h2>
          <span class="text-xs text-gray-400 font-mono">Assinaturas Vigentes</span>
        </div>
        <div class="h-64 flex items-center justify-center relative">
          <canvas id="chartPlanos"></canvas>
        </div>
      </div>

      <!-- Gráfico Pagamentos -->
      <div class="glass-card rounded-2xl p-6">
        <div class="flex items-center justify-between mb-4">
          <h2 class="text-sm font-bold uppercase tracking-wider text-gray-200 flex items-center gap-2">
            <i class="fa-solid fa-credit-card text-indigo-400"></i> Formas de Pagamento
          </h2>
          <span class="text-xs text-gray-400 font-mono">Histórico de Pedidos</span>
        </div>
        <div class="h-64 flex items-center justify-center relative">
          <canvas id="chartPagamentos"></canvas>
        </div>
      </div>

    </div>

    <!-- PRÓXIMOS VENCIMENTOS E ALERTAS -->
    <div class="glass-card rounded-2xl p-6">
      <div class="flex flex-wrap items-center justify-between gap-3 mb-4">
        <div>
          <h2 class="text-sm font-bold uppercase tracking-wider text-gray-200 flex items-center gap-2">
            <i class="fa-solid fa-clock text-amber-400"></i> Próximos Vencimentos & Régua de Cobrança
          </h2>
          <p class="text-xs text-gray-400 mt-0.5">Clientes monitorados para renovação automática</p>
        </div>
        <a href="http://localhost:3000" target="_blank" rel="noopener noreferrer" class="text-xs text-indigo-400 hover:text-indigo-300 font-medium flex items-center gap-1.5 transition">
          <i class="fa-solid fa-arrow-up-right-from-square"></i> Abrir Painel Chatwoot
        </a>
      </div>

      <div class="overflow-x-auto custom-scroll">
        <table class="w-full text-left text-xs text-gray-300">
          <thead class="text-[11px] text-gray-400 uppercase bg-gray-900/60 border-b border-gray-800">
            <tr>
              <th class="py-3 px-4">Cliente / Contato</th>
              <th class="py-3 px-4">Plano</th>
              <th class="py-3 px-4">Data Vencimento</th>
              <th class="py-3 px-4">Status / Dias</th>
              <th class="py-3 px-4">Último Aviso</th>
              <th class="py-3 px-4 text-right">Ação Direta</th>
            </tr>
          </thead>
          <tbody id="vencimentosBody" class="divide-y divide-gray-800/60">
            <tr>
              <td colspan="6" class="text-center py-8 text-gray-500">Carregando dados de vencimento...</td>
            </tr>
          </tbody>
        </table>
      </div>
    </div>

    <!-- ÚLTIMOS PEDIDOS REGISTRADOS -->
    <div class="glass-card rounded-2xl p-6">
      <h2 class="text-sm font-bold uppercase tracking-wider text-gray-200 mb-3 flex items-center gap-2">
        <i class="fa-solid fa-receipt text-emerald-400"></i> Últimos Pedidos Concluídos no CRM
      </h2>
      <div class="overflow-x-auto custom-scroll">
        <table class="w-full text-left text-xs text-gray-300">
          <thead class="text-[11px] text-gray-400 uppercase bg-gray-900/60 border-b border-gray-800">
            <tr>
              <th class="py-2.5 px-4">ID</th>
              <th class="py-2.5 px-4">Telefone</th>
              <th class="py-2.5 px-4">Plano Adquirido</th>
              <th class="py-2.5 px-4">Valor</th>
              <th class="py-2.5 px-4">Pagamento</th>
              <th class="py-2.5 px-4">Data/Hora</th>
            </tr>
          </thead>
          <tbody id="pedidosBody" class="divide-y divide-gray-800/60">
            <tr>
              <td colspan="6" class="text-center py-6 text-gray-500">Carregando pedidos recentes...</td>
            </tr>
          </tbody>
        </table>
      </div>
    </div>

  </main>

  <!-- FOOTER -->
  <footer class="glass-card border-t border-gray-800/80 py-4 px-6 text-center text-xs text-gray-500">
    Chatbot WhatsApp IMPORPLAY • Integração n8n, Evolution API, PostgreSQL e Chatwoot
  </footer>

  <!-- JS LOGIC -->
  <script>
    let chartPlanosInstance = null;
    let chartPagamentosInstance = null;

    function formatCurrency(val) {
      return new Intl.NumberFormat('pt-BR', { style: 'currency', currency: 'BRL' }).format(val || 0);
    }

    function showToast(msg, isSuccess = true) {
      const toast = document.getElementById('toast');
      const toastMsg = document.getElementById('toastMsg');
      const toastIcon = document.getElementById('toastIcon');
      toastMsg.textContent = msg;
      toastIcon.className = isSuccess ? 'fa-solid fa-circle-check text-emerald-400 text-lg' : 'fa-solid fa-triangle-exclamation text-rose-400 text-lg';
      toast.classList.remove('translate-y-20', 'opacity-0');
      setTimeout(() => {
        toast.classList.add('translate-y-20', 'opacity-0');
      }, 4000);
    }

    async function triggerAction(action) {
      const btn = action === 'trigger-billing' ? document.getElementById('btnBilling') : document.getElementById('btnBackup');
      const originalNodes = Array.from(btn.childNodes).map(n => n.cloneNode(true));
      btn.textContent = 'Processando...';
      btn.disabled = true;

      try {
        const res = await fetch(`/api/actions/${action}`, { method: 'POST' });
        const data = await res.json();
        showToast(data.message, data.success);
        if (data.success) fetchMetrics();
      } catch (err) {
        showToast('Erro de conexão ao executar ação.', false);
      } finally {
        btn.replaceChildren(...originalNodes);
        btn.disabled = false;
      }
    }

    function updateServicesStatus(srv) {
      if (!srv) return;
      const dotPg = document.getElementById('dotPg');
      const lblPg = document.getElementById('lblPg');
      dotPg.className = srv.postgres ? 'w-2 h-2 rounded-full bg-emerald-500 animate-pulse' : 'w-2 h-2 rounded-full bg-rose-500';
      lblPg.textContent = srv.postgres ? 'PostgreSQL Conectado' : 'PostgreSQL Offline';

      const dotN8n = document.getElementById('dotN8n');
      const lblN8n = document.getElementById('lblN8n');
      dotN8n.className = srv.n8n_bot_active ? 'w-2 h-2 rounded-full bg-cyan-500 animate-pulse' : 'w-2 h-2 rounded-full bg-amber-500';
      lblN8n.textContent = srv.n8n_bot_active ? 'n8n Bot Ativo' : 'n8n Bot Pausado';

      const dotWpp = document.getElementById('dotWpp');
      const lblWpp = document.getElementById('lblWpp');
      const isOpen = srv.whatsapp === 'open';
      dotWpp.className = isOpen ? 'w-2 h-2 rounded-full bg-emerald-500 animate-pulse' : 'w-2 h-2 rounded-full bg-rose-500';
      lblWpp.textContent = isOpen ? 'WhatsApp Conectado' : `WhatsApp (${srv.whatsapp || 'close'})`;
    }

    async function fetchMetrics() {
      const refreshIcon = document.getElementById('refreshIcon');
      refreshIcon.classList.add('fa-spin');

      try {
        const res = await fetch('/api/metrics');
        const d = await res.json();

        document.getElementById('lastUpdate').textContent = d.timestamp;
        updateServicesStatus(d.services);

        // KPIs
        document.getElementById('kpiMrr').textContent = formatCurrency(d.kpis.mrr_estimado);
        document.getElementById('kpiFaturamento').textContent = formatCurrency(d.kpis.faturamento_total);
        document.getElementById('kpiFat30d').textContent = formatCurrency(d.kpis.faturamento_30d);
        document.getElementById('kpiAtivos').textContent = d.kpis.clientes_ativos;
        document.getElementById('kpiTotalClientes').textContent = d.kpis.total_clientes;
        document.getElementById('kpiLeads').textContent = d.kpis.clientes_leads;
        document.getElementById('kpiConversao').textContent = d.kpis.taxa_conversao + '%';
        document.getElementById('kpiTicket').textContent = formatCurrency(d.kpis.ticket_medio);
        document.getElementById('kpiChurn').textContent = d.kpis.taxa_churn + '%';
        document.getElementById('kpiExpirados').textContent = d.kpis.clientes_expirados;
        document.getElementById('kpiRetencao').textContent = d.kpis.taxa_retencao + '%';
        document.getElementById('kpiHumano').textContent = d.kpis.em_atendimento;

        renderChartPlanos(d.planos);
        renderChartPagamentos(d.pagamentos);
        renderVencimentos(d.proximos_vencimentos);
        renderPedidos(d.ultimos_pedidos);
      } catch (e) {
        console.error('Falha ao atualizar métricas:', e);
      } finally {
        setTimeout(() => refreshIcon.classList.remove('fa-spin'), 600);
      }
    }

    function renderChartPlanos(planos) {
      const ctx = document.getElementById('chartPlanos').getContext('2d');
      const labels = planos.length ? planos.map(p => p.plano.replace(' (Mensal)', '')) : ['Sem planos vigentes'];
      const values = planos.length ? planos.map(p => p.qtd) : [0];

      if (chartPlanosInstance) chartPlanosInstance.destroy();

      chartPlanosInstance = new Chart(ctx, {
        type: 'doughnut',
        data: {
          labels: labels,
          datasets: [{
            data: values,
            backgroundColor: ['#06b6d4', '#6366f1', '#a855f7', '#ec4899', '#3b82f6'],
            borderWidth: 0
          }]
        },
        options: {
          responsive: true,
          maintainAspectRatio: false,
          plugins: {
            legend: { position: 'bottom', labels: { color: '#9ca3af', font: { size: 11 } } }
          },
          cutout: '70%'
        }
      });
    }

    function renderChartPagamentos(pagamentos) {
      const ctx = document.getElementById('chartPagamentos').getContext('2d');
      const labels = pagamentos.length ? pagamentos.map(p => p.forma) : ['Nenhum'];
      const values = pagamentos.length ? pagamentos.map(p => p.qtd) : [0];

      if (chartPagamentosInstance) chartPagamentosInstance.destroy();

      chartPagamentosInstance = new Chart(ctx, {
        type: 'pie',
        data: {
          labels: labels,
          datasets: [{
            data: values,
            backgroundColor: ['#10b981', '#3b82f6', '#f59e0b', '#8b5cf6'],
            borderWidth: 0
          }]
        },
        options: {
          responsive: true,
          maintainAspectRatio: false,
          plugins: {
            legend: { position: 'bottom', labels: { color: '#9ca3af', font: { size: 11 } } }
          }
        }
      });
    }

    function renderEmptyRow(tbody, message) {
      const tr = document.createElement('tr');
      const td = document.createElement('td');
      td.colSpan = 6;
      td.className = 'text-center py-6 text-gray-500';
      td.textContent = message;
      tr.appendChild(td);
      tbody.replaceChildren(tr);
    }

    function renderVencimentos(list) {
      const tbody = document.getElementById('vencimentosBody');
      if (!list || list.length === 0) {
        renderEmptyRow(tbody, 'Nenhum cliente cadastrado com plano e data de vencimento.');
        return;
      }

      const rows = list.map(c => {
        let badgeColor = 'bg-emerald-500/10 text-emerald-400 border-emerald-500/20';
        let diasLabel = `${c.dias_restantes} dias restantes`;
        if (c.status === 'expirado' || c.dias_restantes < 0) {
          badgeColor = 'bg-rose-500/10 text-rose-400 border-rose-500/20';
          diasLabel = `Vencido há ${Math.abs(c.dias_restantes)} dias`;
        } else if (c.dias_restantes <= 3) {
          badgeColor = 'bg-amber-500/10 text-amber-400 border-amber-500/20';
          diasLabel = c.dias_restantes === 0 ? 'Vence HOJE' : `Vence em ${c.dias_restantes}d`;
        } else if (c.dias_restantes <= 7) {
          badgeColor = 'bg-yellow-500/10 text-yellow-300 border-yellow-500/20';
        }

        const tr = document.createElement('tr');
        tr.className = 'hover:bg-gray-800/40 transition';

        const tdCliente = document.createElement('td');
        tdCliente.className = 'py-3 px-4 font-semibold text-white';
        tdCliente.textContent = c.nome;
        const divPhone = document.createElement('div');
        divPhone.className = 'text-[11px] text-gray-400 font-mono font-normal';
        divPhone.textContent = c.telefone;
        tdCliente.appendChild(divPhone);

        const tdPlano = document.createElement('td');
        tdPlano.className = 'py-3 px-4';
        tdPlano.textContent = c.plano;

        const tdExp = document.createElement('td');
        tdExp.className = 'py-3 px-4 font-mono';
        tdExp.textContent = c.data_exp;

        const tdStatus = document.createElement('td');
        tdStatus.className = 'py-3 px-4';
        const spanBadge = document.createElement('span');
        spanBadge.className = `px-2 py-0.5 rounded-full text-[10px] font-semibold border ${badgeColor}`;
        spanBadge.textContent = diasLabel;
        tdStatus.appendChild(spanBadge);

        const tdAviso = document.createElement('td');
        tdAviso.className = 'py-3 px-4 text-gray-400';
        tdAviso.textContent = c.ultimo_aviso;

        const tdAction = document.createElement('td');
        tdAction.className = 'py-3 px-4 text-right space-x-2';
        const cleanDigits = String(c.telefone || '').replace(/\\D/g, '');
        if (cleanDigits) {
          const link = document.createElement('a');
          link.href = `https://wa.me/${cleanDigits}`;
          link.target = '_blank';
          link.rel = 'noopener noreferrer';
          link.className = 'px-2 py-1 rounded bg-emerald-600/20 hover:bg-emerald-600/30 text-emerald-400 border border-emerald-500/30 text-[11px] transition inline-flex items-center gap-1';
          const icon = document.createElement('i');
          icon.className = 'fa-brands fa-whatsapp';
          link.append(icon, document.createTextNode(' WhatsApp'));
          tdAction.appendChild(link);
        }

        tr.append(tdCliente, tdPlano, tdExp, tdStatus, tdAviso, tdAction);
        return tr;
      });

      tbody.replaceChildren(...rows);
    }

    function renderPedidos(pedidos) {
      const tbody = document.getElementById('pedidosBody');
      if (!pedidos || pedidos.length === 0) {
        renderEmptyRow(tbody, 'Nenhum pedido concluído até o momento.');
        return;
      }

      const rows = pedidos.map(p => {
        const tr = document.createElement('tr');
        tr.className = 'hover:bg-gray-800/40 transition';

        const tdId = document.createElement('td');
        tdId.className = 'py-2.5 px-4 font-mono text-gray-400';
        tdId.textContent = `#${p.id}`;

        const tdPhone = document.createElement('td');
        tdPhone.className = 'py-2.5 px-4 font-mono font-medium text-white';
        tdPhone.textContent = p.telefone;

        const tdPlano = document.createElement('td');
        tdPlano.className = 'py-2.5 px-4';
        tdPlano.textContent = p.plano;

        const tdValor = document.createElement('td');
        tdValor.className = 'py-2.5 px-4 font-bold text-emerald-400';
        tdValor.textContent = formatCurrency(p.valor);

        const tdPag = document.createElement('td');
        tdPag.className = 'py-2.5 px-4';
        const spanPag = document.createElement('span');
        spanPag.className = 'px-2 py-0.5 rounded bg-gray-800 text-gray-300 text-[10px]';
        spanPag.textContent = p.forma_pagamento;
        tdPag.appendChild(spanPag);

        const tdData = document.createElement('td');
        tdData.className = 'py-2.5 px-4 text-gray-400 font-mono';
        tdData.textContent = p.data;

        tr.append(tdId, tdPhone, tdPlano, tdValor, tdPag, tdData);
        return tr;
      });

      tbody.replaceChildren(...rows);
    }

    fetchMetrics();
    setInterval(fetchMetrics, 30000);
  </script>
</body>
</html>
"""


# ==============================================================================
# HTTP HANDLER COM CABEÇALHOS DE SEGURANÇA & PROTEÇÃO CSRF
# ==============================================================================

class DashboardHandler(BaseHTTPRequestHandler):
    def log_message(self, format, *args):
        pass

    def _send_security_headers(self):
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("X-Frame-Options", "DENY")
        self.send_header("Referrer-Policy", "strict-origin-when-cross-origin")
        self.send_header("Cross-Origin-Resource-Policy", "same-origin")
        self.send_header("Content-Security-Policy", "frame-ancestors 'none'; object-src 'none'; base-uri 'none'")

    def do_GET(self):
        if self.path == "/" or self.path.startswith("/?"):
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self._send_security_headers()
            self.end_headers()
            self.wfile.write(HTML_TEMPLATE.encode("utf-8"))
        elif self.path == "/api/metrics":
            data = get_metrics_data()
            self.send_response(200)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self._send_security_headers()
            self.end_headers()
            self.wfile.write(json.dumps(data, ensure_ascii=False).encode("utf-8"))
        else:
            self.send_response(404)
            self._send_security_headers()
            self.end_headers()

    def do_POST(self):
        # Proteção contra CSRF cross-site via Fetch Metadata (Sec-Fetch-Site)
        sec_site = self.headers.get("Sec-Fetch-Site", "")
        if sec_site and sec_site not in ("same-origin", "none"):
            self.send_response(403)
            self._send_security_headers()
            self.end_headers()
            self.wfile.write(b'{"success": false, "message": "Requisicao cross-site bloqueada."}')
            return

        if self.path == "/api/actions/trigger-billing":
            res = trigger_billing_action()
            self.send_response(200)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self._send_security_headers()
            self.end_headers()
            self.wfile.write(json.dumps(res, ensure_ascii=False).encode("utf-8"))
        elif self.path == "/api/actions/backup":
            res = trigger_backup_action()
            self.send_response(200)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self._send_security_headers()
            self.end_headers()
            self.wfile.write(json.dumps(res, ensure_ascii=False).encode("utf-8"))
        else:
            self.send_response(404)
            self._send_security_headers()
            self.end_headers()


def start_dashboard_server(port=DASHBOARD_PORT, host=DASHBOARD_HOST):
    """Inicia o servidor do Dashboard de forma blocante."""
    try:
        server = ThreadedHTTPServer((host, port), DashboardHandler)
    except OSError as e:
        print(f"[Dashboard] Porta {port} já está em uso ou indisponível ({e}).")
        return
    print(f"[Dashboard] Servidor iniciado com sucesso em http://localhost:{port}")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        server.server_close()


def start_dashboard_thread(port=DASHBOARD_PORT):
    """Inicia o servidor do Dashboard em segundo plano (background thread)."""
    t = threading.Thread(target=start_dashboard_server, args=(port,), daemon=True)
    t.start()
    return t


if __name__ == "__main__":
    port = DASHBOARD_PORT
    if len(sys.argv) > 1 and sys.argv[1].isdigit():
        port = int(sys.argv[1])
    print("=" * 65)
    print("  IMPORPLAY - DASHBOARD DE MÉTRICAS E CRM (WEB)")
    print("=" * 65)
    print(f"  Acesse no seu navegador: http://localhost:{port}")
    print("  Pressione CTRL+C para encerrar.")
    print("=" * 65)
    start_dashboard_server(port)
