# VVTV — Início Rápido

Guia rápido para colocar a VVTV no ar em minutos.

## 🚀 Setup Inicial

### 1. Clone e Setup

```bash
# Clone o repositório
git clone <repo-url>
cd voulezvous-tv-claude

# Execute setup automático
chmod +x setup.sh
./setup.sh
```

### 2. Configure

**Cartão do Dono** (`vvtv/config/owner_card.yaml`):
```bash
# Copiar exemplo e editar
cp vvtv/config/owner_card.example.yaml vvtv/config/owner_card.yaml
nano vvtv/config/owner_card.yaml
```

Principais configurações:
- `content.keywords`: Palavras-chave para descoberta
- `quotas.music_percentage`: % de música (padrão 25%)
- `quality.min_resolution`: Resolução mínima (padrão 720p)

**Variáveis de Ambiente** (`.env`):
```bash
# Copiar exemplo e editar
cp .env.example .env
nano .env
```

Necessário:
- `ANTHROPIC_API_KEY`: Sua chave da API da Anthropic
- `STREAM_URL`: URL do servidor de streaming (RTMP)
- `STREAM_KEY`: Chave de streaming (se aplicável)

### 3. Inicie

```bash
# Ativar ambiente virtual
source venv/bin/activate

# Iniciar VVTV
python run.py
```

## 📊 Monitoramento

**Dashboard Web:**
- Abra: http://localhost:8080
- Atualiza automaticamente a cada 10s
- Mostra: saúde, buffer, fila, downloads, qualidade

**Logs:**
- Console: saída padrão com cores
- Arquivos: `./logs/vvtv_*.log`

## 🎛️ Operação Diária

### O que o sistema faz automaticamente:

1. **Descoberta** (a cada 5 min)
   - Pesquisa conteúdo baseado no Cartão do Dono
   - Salva apenas metadados (sem baixar)

2. **Agendamento T-4h** (a cada 1 hora)
   - Escolhe conteúdo para próximas janelas
   - Aplica estratégias (prime time, daytime, etc.)

3. **Curadoria** (antes de baixar)
   - IA analisa schedule
   - Sugere ou faz pequenos ajustes
   - Respeita limites de segurança

4. **Download & Qualidade**
   - Baixa conteúdo via navegador (HD real)
   - Valida qualidade
   - Normaliza áudio
   - Remux se necessário

5. **Transmissão 24/7**
   - Mantém buffer de conteúdo
   - Transmite sem parar
   - Modo emergência se buffer baixo

6. **Aprendizado D+1** (4h da manhã)
   - Analisa métricas do dia anterior
   - Faz micro-ajustes
   - Teste A/B se configurado

### O que você faz:

- **Mensal/Quinzenal**: Revisar e ajustar Cartão do Dono
- **Quando necessário**: Resolver alertas críticos

## 🔧 Comandos Úteis

```bash
# Ver status
curl http://localhost:8080/api/metrics | jq

# Limpar descobertas antigas (>30 dias)
# TODO: implementar comando CLI

# Backup
tar -czf backup-vvtv-$(date +%Y%m%d).tar.gz storage/

# Logs em tempo real
tail -f logs/vvtv_*.log
```

## 🚨 Solução de Problemas

### Buffer baixo
- **Causa**: Downloads lentos ou falhando
- **Solução**: Verificar conexão, checar logs de download

### Descobertas = 0
- **Causa**: Palavras-chave muito específicas, API bloqueada
- **Solução**: Ajustar keywords no owner_card.yaml

### Stream inativo
- **Causa**: URL/chave incorreta, servidor down
- **Solução**: Verificar .env, testar URL manualmente

### Qualidade baixa
- **Causa**: Padrões muito altos, fontes ruins
- **Solução**: Ajustar `quality` no owner_card.yaml

## 📈 Métricas Importantes

| Métrica | Ideal | Ação se Baixo |
|---------|-------|---------------|
| Saúde Geral | >80% | Investigar buffer e downloads |
| Buffer | >120min | Aumentar descoberta |
| Taxa de Sucesso (Downloads) | >70% | Revisar fontes |
| Qualidade Média | >70% | Ajustar padrões |

## 🎯 Próximos Passos

1. **Dias 1-3**: Observar e ajustar
   - Deixar rodar com Curador apenas observando
   - Revisar descobertas no catálogo
   - Ajustar keywords se necessário

2. **Semana 1**: Habilitar Curador
   - Liberar small ajustes em horário nobre
   - Monitorar decisões do Curador

3. **Mês 1**: Otimizar
   - Analisar métricas mensais
   - Ajustar quotas e estratégias
   - Habilitar aprendizado D+1

## 📚 Documentação Completa

- [README.md](README.md) — Visão geral do sistema
- [vvtv/config/owner_card.example.yaml](vvtv/config/owner_card.example.yaml) — Todas as opções de configuração
- Código fonte — Todos os módulos estão documentados

## 💡 Dicas

- **Comece pequeno**: Poucas keywords, ajuste depois
- **Monitore o buffer**: Deve estar sempre >60min
- **Confie no sistema**: Foi feito para rodar sozinho
- **Revise mensalmente**: O Cartão do Dono é sua bússola

---

**Problemas?** Abra uma issue no repositório.
