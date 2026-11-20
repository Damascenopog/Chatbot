-- ==============================================================================
-- Schema do CRM para Chatbot IMPORPLAY (PostgreSQL)
-- ==============================================================================

CREATE TABLE IF NOT EXISTS crm_clientes (
    id SERIAL PRIMARY KEY,
    telefone VARCHAR(50) UNIQUE NOT NULL,
    remote_jid VARCHAR(100),
    nome VARCHAR(100),
    status VARCHAR(30) DEFAULT 'lead',              -- 'lead', 'ativo', 'expirado', 'em_atendimento'
    plano_atual VARCHAR(100),
    data_inicio TIMESTAMP WITH TIME ZONE,
    data_expiracao TIMESTAMP WITH TIME ZONE,
    forma_pagamento VARCHAR(50),
    total_compras INT DEFAULT 0,
    etapa_conversa VARCHAR(50) DEFAULT 'menu',
    plano_pendente VARCHAR(100),
    dias_pendentes INT DEFAULT 0,
    em_atendimento BOOLEAN DEFAULT false,
    banner_enviado BOOLEAN DEFAULT false,
    login_app VARCHAR(100),
    senha_app VARCHAR(100),
    servidor_dns VARCHAR(255),
    ultimo_aviso_cobranca DATE,
    observacoes TEXT,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX IF NOT EXISTS idx_crm_clientes_telefone ON crm_clientes(telefone);
CREATE INDEX IF NOT EXISTS idx_crm_clientes_status ON crm_clientes(status);
CREATE INDEX IF NOT EXISTS idx_crm_clientes_expiracao ON crm_clientes(data_expiracao);
CREATE INDEX IF NOT EXISTS idx_crm_clientes_ultimo_aviso ON crm_clientes(ultimo_aviso_cobranca);
CREATE INDEX IF NOT EXISTS idx_crm_clientes_cobranca ON crm_clientes(status, data_expiracao, ultimo_aviso_cobranca);

CREATE TABLE IF NOT EXISTS crm_historico_pedidos (
    id SERIAL PRIMARY KEY,
    cliente_id INT REFERENCES crm_clientes(id) ON DELETE CASCADE,
    telefone VARCHAR(50) NOT NULL,
    plano VARCHAR(100) NOT NULL,
    valor NUMERIC(10, 2),
    forma_pagamento VARCHAR(50),
    status VARCHAR(30) DEFAULT 'concluido',         -- 'aguardando_pagamento', 'concluido', 'cancelado'
    data_pedido TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX IF NOT EXISTS idx_crm_pedidos_telefone ON crm_historico_pedidos(telefone);
