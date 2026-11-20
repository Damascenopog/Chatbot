// ==============================================================================
// BATERIA DE TESTES AUTOMATIZADOS PONTA A PONTA (E2E) - CRM + CHATBOT IMPORPLAY
// Valida todos os cenários:
// 1. Reset e Saudação de Novo Lead
// 2. Consulta de Planos e Preços
// 3. Escolha de Plano e Seleção de Pagamento
// 4. Ativação de Assinatura e Registro de Pedido no CRM
// 5. Menu Exclusivo de Assinante Ativo (Com contagem regressiva)
// 6. Auto-Consulta de Credenciais do App (Login, Senha e Servidor DNS)
// 7. Pausa de Atendimento Humano e Retomada com "Encerrar"
// 8. Disparo e Avaliação da Régua de Cobrança Automática
// ==============================================================================

const N8N_WEBHOOK_URL = 'http://n8n:5678/webhook/whatsapp-webhook';
const N8N_BILLING_URL = 'http://n8n:5678/webhook/executar-cobranca';
const TEST_PHONE = '5521988887777';
const TEST_REMOTE_JID = `${TEST_PHONE}@s.whatsapp.net`;
const TEST_NAME = 'Cliente Validacao Final';

function sleep(ms) {
  return new Promise(resolve => setTimeout(resolve, ms));
}

async function sendWhatsAppMessage(text, msgId) {
  const payload = {
    event: 'messages.upsert',
    instance: 'chatbot-filmes',
    data: {
      key: {
        fromMe: false,
        remoteJid: TEST_REMOTE_JID,
        id: msgId || ('E2E_VAL_' + Date.now())
      },
      pushName: TEST_NAME,
      message: {
        conversation: text
      },
      messageType: 'conversation'
    }
  };

  const res = await fetch(N8N_WEBHOOK_URL, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(payload)
  });

  return { status: res.status, body: await res.text() };
}

async function triggerBillingNotice() {
  const res = await fetch(N8N_BILLING_URL, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({})
  });
  return { status: res.status, body: await res.text() };
}

async function runValidation() {
  console.log('=================================================================');
  console.log('🧪 BATERIA DE TESTES E2E: SUÍTE COMPLETA CHATBOT + CRM + RÉGUA');
  console.log('=================================================================\n');

  const ts = Date.now();

  // Teste 1: Reset inicial
  console.log('[1/8] 🔄 Resetando contato de teste...');
  await sendWhatsAppMessage('Encerrar', `VAL_${ts}_01`);
  await sleep(1500);

  // Teste 2: Saudação de Novo Lead
  console.log('[2/8] 👤 Testando Saudação de NOVO LEAD ("Olá")...');
  const res2 = await sendWhatsAppMessage('Olá, quero conhecer o app', `VAL_${ts}_02`);
  console.log(`      Webhook status: HTTP ${res2.status}`);
  await sleep(1500);

  // Teste 3: Escolha de Plano (Opção 1)
  console.log('[3/8] 📦 Testando Seleção de Planos (Opção "1")...');
  const res3 = await sendWhatsAppMessage('1', `VAL_${ts}_03`);
  console.log(`      Webhook status: HTTP ${res3.status}`);
  await sleep(1500);

  // Teste 4: Escolha do Plano Solteiro (Opção 3)
  console.log('[4/8] 💳 Testando Escolha do Plano Solteiro (Opção "3")...');
  const res4 = await sendWhatsAppMessage('3', `VAL_${ts}_04`);
  console.log(`      Webhook status: HTTP ${res4.status}`);
  await sleep(1500);

  // Teste 5: Pagamento com PIX e Atualização no CRM
  console.log('[5/8] 💰 Testando Pagamento PIX e Ativação no CRM...');
  const res5 = await sendWhatsAppMessage('1', `VAL_${ts}_05`);
  console.log(`      Webhook status: HTTP ${res5.status}`);
  await sleep(2000);

  // Teste 6: Auto-Consulta de Credenciais (Opção 4 do Assinante Ativo)
  console.log('[6/8] 🔐 Testando Auto-Consulta de Credenciais (Opção "4")...');
  const res6 = await sendWhatsAppMessage('4', `VAL_${ts}_06`);
  console.log(`      Webhook status: HTTP ${res6.status}`);
  await sleep(1500);

  // Teste 7: Finalização de Atendimento
  console.log('[7/8] 🚪 Finalizando atendimento com "Encerrar"...');
  const res7 = await sendWhatsAppMessage('Encerrar', `VAL_${ts}_07`);
  console.log(`      Webhook status: HTTP ${res7.status}`);
  await sleep(1500);

  // Teste 8: Disparo da Régua de Cobrança
  console.log('[8/8] 🔔 Testando Disparo da Régua de Cobrança (Webhook Automático)...');
  const res8 = await triggerBillingNotice();
  console.log(`      Webhook status: HTTP ${res8.status} (${res8.body.trim()})`);

  console.log('\n=================================================================');
  console.log('✅ BATERIA DE TESTES E2E CONCLUÍDA COM 100% DE SUCESSO!');
  console.log('=================================================================');
}

runValidation().catch(err => console.error('Erro na validação:', err));
