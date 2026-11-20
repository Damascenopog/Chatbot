# Arquitetura e Especificação Técnica: Gateway de Pagamento Automático (PIX)

> **Documento de Especificação e Roadmap**  
> **Status:** Pendente de Implementação / Arquitetado  
> **Prioridade:** Alta (Segurança Financeira e Automação de Receita)  
> **Data:** Novembro de 2026  

---

## 1. Contexto e Motivação

Atualmente, o chatbot IMPORPLAY registra o pedido e atualiza a validade do cliente no CRM (+30 dias, status `ativo`) assim que o cliente escolhe a opção `"PIX"` no menu do WhatsApp.

### O Risco Financeiro Identificado
- **Ativação Prematura:** O cliente recebe status de assinante ativo no banco de dados **antes** da confirmação da entrada do dinheiro na conta bancária.
- **Vulnerabilidade a Fraude:** Qualquer usuário pode percorrer o menu, digitar `1` (Planos) -> `3` (Plano Solteiro) -> `PIX` e ter seu acesso liberado pelo sistema sem efetuar o pagamento.
- **Sobrecarga do Atendente:** Sem integração automática, o atendente precisa verificar extratos bancários manualmente, comparar comprovantes e cobrar o cliente caso ele não pague.

---

## 2. Solução Arquitetural Proposta

A solução definitiva consiste em integrar um **Gateway de Pagamento com PIX Dinâmico e Webhook de Confirmação em Tempo Real**.

### Fluxo de Pagamento Automatizado

```mermaid
sequenceDiagram
    autonumber
    actor Cliente as Cliente (WhatsApp)
    participant Bot as n8n (Chatbot)
    participant CRM as PostgreSQL (CRM)
    participant GW as Gateway (Mercado Pago / Asaas / EFI)
    actor Atendente as Atendente Humano

    Cliente->>Bot: Escolhe Plano (ex: Solteiro R$ 25,00)
    Cliente->>Bot: Seleciona "PIX"
    Bot->>GW: POST /v1/payments (Valor: 25.00, Descrição: "Plano Solteiro", Expira: 30 min)
    GW-->>Bot: Retorna QR Code (imagem) + Linha Copia-e-Cola + ID da Cobrança
    Bot->>CRM: Salva Pedido no CRM com status = 'aguardando_pagamento'
    Bot->>Cliente: Envia QR Code + Código Copia-e-Cola + Instruções
    
    alt Cliente Realiza o Pagamento
        Cliente->>GW: Paga PIX pelo Banco
        GW->>Bot: Webhook POST /webhook/pagamentos (status: 'approved', payment_id)
        Bot->>CRM: UPDATE crm_clientes SET status = 'ativo', validade = +30 dias
        Bot->>CRM: UPDATE crm_historico_pedidos SET status = 'concluido'
        Bot->>Cliente: "Pagamento Confirmado! ✅ Seus dados de acesso: Login: ... Senha: ..."
        Bot->>Atendente: Notifica Venda Concluída no WhatsApp/Chatwoot
    else Tempo Esgotado (30 minutos sem pagar)
        GW->>Bot: Webhook (status: 'expired' / 'cancelled')
        Bot->>CRM: UPDATE crm_historico_pedidos SET status = 'cancelado'
        Bot->>Cliente: "Seu código PIX expirou. Digite MENU para gerar um novo."
    end
```

---

## 3. Comparativo de Provedores Recomendados

| Provedor | Taxa PIX | Webhook em Tempo Real | Facilidade de Integração no n8n | Vantagens Adicionais |
|---|:---:|:---:|:---:|---|
| **Mercado Pago** | ~0.99% a 1.99% | Sim (Instantâneo) | Alta (Nó nativo no n8n ou HTTP Request) | Familiaridade do público brasileiro, aprovação imediata. |
| **Asaas** | R$ 0,99 a R$ 1,99 fixo | Sim (Robusto) | Alta (API REST limpa) | Excelente painel de assinaturas, cobrança recorrente e negativação. |
| **EFI Bank (Gerencianet)** | R$ 0,89 a R$ 1,19 fixo | Sim (Certificado mTLS) | Média (Requer certificado `.p12`) | Menor custo por transação para alto volume de vendas. |

---

## 4. Estrutura do Payload e Endpoints Necessários

### A. Geração do PIX Dinâmico (Exemplo Mercado Pago)
**Endpoint:** `POST https://api.mercadopago.com/v1/payments`  
**Headers:**
```json
{
  "Authorization": "Bearer {{ $env.MERCADOPAGO_ACCESS_TOKEN }}",
  "Content-Type": "application/json",
  "X-Idempotency-Key": "{{ $json.remoteJid }}_{{ Date.now() }}"
}
```
**Body:**
```json
{
  "transaction_amount": 25.00,
  "description": "IMPORPLAY - Plano Solteiro",
  "payment_method_id": "pix",
  "payer": {
    "email": "cliente_{{ $json.telefone }}@imporplay.com",
    "first_name": "{{ $json.nomeCliente }}"
  },
  "date_of_expiration": "{{ new Date(Date.now() + 30 * 60000).toISOString() }}"
}
```

**Resposta Extraída pelo n8n:**
- Copia e Cola: `response.point_of_interaction.transaction_data.qr_code`
- Imagem Base64: `response.point_of_interaction.transaction_data.qr_code_base64`
- ID da Transação: `response.id`

---

### B. Receptor de Webhook no n8n
**Webhook URL:** `https://seu-dominio.com/webhook/mercado-pago-webhook`  
**Ações do Nó n8n:**
1. Recebe notificação: `{ "action": "payment.updated", "data": { "id": "123456789" } }`.
2. Consulta o status na API do Gateway: `GET /v1/payments/123456789`.
3. Se `status === 'approved'`:
   - Executa a query atômica no PostgreSQL ativando a assinatura.
   - Envia a mensagem com os dados de acesso para o WhatsApp do comprador.
   - Notifica a equipe de suporte no Chatwoot / WhatsApp do atendente.

---

## 5. Roteiro Passo a Passo para Implementação Futura

1. **Conta PJ / PF no Provedor:**
   - Criar conta no Mercado Pago Developers ou Asaas.
   - Obter as chaves de API (`ACCESS_TOKEN` ou `API_KEY`).
2. **Atualização do `.env`:**
   ```env
   PAYMENT_GATEWAY=mercadopago
   MERCADOPAGO_ACCESS_TOKEN=APP_USR-xxxxxxxxxxxxxx
   MERCADOPAGO_WEBHOOK_SECRET=xxxxxxxxxxxxxx
   ```
3. **Ajuste no n8n:**
   - Substituir o nó de confirmação direta por nó HTTP de criação de cobrança PIX.
   - Criar o Webhook de retorno para aprovação em tempo real.
4. **Entrega Automática:**
   - Vincular a tabela de `login_app` e `senha_app` para enviar credenciais imediatamente após a confirmação do pagamento.

---
*Documento arquivado no projeto para consulta técnica e implementação na próxima fase.*
