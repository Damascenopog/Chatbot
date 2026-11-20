# ==============================================================================
# Script de Inicialização e Verificação do Chatwoot
# ==============================================================================

Write-Host "`n🚀 Subindo containers do Chatwoot (Postgres Vector, Web e Worker)..." -ForegroundColor Cyan

docker compose up -d chatwoot-postgres chatwoot-web chatwoot-worker

Write-Host "`n⏳ Aguardando os serviços inicializarem..." -ForegroundColor Yellow
Start-Sleep -Seconds 10

docker compose ps chatwoot-postgres chatwoot-web chatwoot-worker

# Garantir parâmetro de timeout no banco de dados para evitar 'Net::ReadTimeout'
Write-Host "`n🔧 Pré-configurando WEBHOOK_TIMEOUT = 30s no Chatwoot..." -ForegroundColor Cyan
docker exec chatwoot-postgres psql -U chatwoot -d chatwoot_production -c "
    INSERT INTO installation_configs (name, serialized_value, created_at, updated_at, locked)
    VALUES ('WEBHOOK_TIMEOUT', to_json('--- !ruby/hash:ActiveSupport::HashWithIndifferentAccess' || E'\n' || 'value: 30' || E'\n')::jsonb, NOW(), NOW(), false)
    ON CONFLICT (name) DO UPDATE 
    SET serialized_value = to_json('--- !ruby/hash:ActiveSupport::HashWithIndifferentAccess' || E'\n' || 'value: 30' || E'\n')::jsonb, updated_at = NOW();
" | Out-Null

Write-Host "`n" -NoNewline
Write-Host "=" * 60 -ForegroundColor DarkGray
Write-Host "🎉 CHATWOOT INSTALADO COM SUCESSO!" -ForegroundColor Green
Write-Host "=" * 60 -ForegroundColor DarkGray
Write-Host "  URL de Acesso:  http://localhost:3000" -ForegroundColor White
Write-Host "  Painel Admin:   http://localhost:3000/app/login" -ForegroundColor White
Write-Host "=" * 60 -ForegroundColor DarkGray
Write-Host "`n👉 Passos para Primeiro Acesso e Conexão:" -ForegroundColor Yellow
Write-Host "  1. Acesse http://localhost:3000 no navegador e crie sua conta de Administrador."
Write-Host "  2. No Chatwoot, clique na sua foto/nome no canto inferior esquerdo > 'Configurações do Perfil'."
Write-Host "  3. Role até o final da página e copie seu 'Token de Acesso'."
Write-Host "  4. Execute no PowerShell:" -ForegroundColor White
Write-Host "     .\conectar-chatwoot.ps1 -ChatwootToken 'SEU_TOKEN_AQUI'" -ForegroundColor Cyan
Write-Host ""
