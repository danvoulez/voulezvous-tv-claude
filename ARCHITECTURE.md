# VVTV — Arquitetura

Documentação técnica da arquitetura do sistema.

## Visão Geral

```
┌─────────────────────────────────────────────────────────────┐
│                       VVTV Engine                           │
│                     (Core Orchestrator)                     │
└─────────────────────────────────────────────────────────────┘
         │
         ├──> Discovery Engine ──> Content Catalog (JSON)
         │         │
         │         └──> Sources (YouTube, Vimeo, SoundCloud)
         │
         ├──> Scheduler Engine (T-4h)
         │         │
         │         └──> Strategies (Balanced, Quality First)
         │
         ├──> Curator (AI Vigilante)
         │         │
         │         └──> Claude API (análise & decisões)
         │
         ├──> Downloader
         │         │
         │         ├──> Playwright (browser automation)
         │         └──> yt-dlp (fallback)
         │
         ├──> Quality Processor
         │         │
         │         └──> ffmpeg/ffprobe
         │
         ├──> Transmission
         │         │
         │         ├──> Queue (FIFO with buffer)
         │         └──> Streamer (ffmpeg RTMP)
         │
         ├──> Learning Engine (D+1)
         │         │
         │         └──> A/B Testing
         │
         └──> Metrics & Dashboard
                   │
                   └──> Flask Web UI
```

## Módulos

### 1. Discovery

**Responsabilidade**: Descobrir e catalogar conteúdo (sem baixar).

**Componentes**:
- `ContentCatalog`: Armazenamento JSON (thread-safe)
- `DiscoveryEngine`: Orquestra descoberta contínua
- `Sources`: Interfaces para YouTube, Vimeo, etc.

**Storage**:
```
storage/catalog/
├── videos.jsonl    # Um vídeo por linha (JSON)
├── music.jsonl     # Uma música por linha
└── index.json      # Índice rápido
```

**Fluxo**:
1. Gera queries baseadas no Cartão do Dono
2. Consulta sources (YouTube, etc.)
3. Extrai metadados (sem baixar)
4. Salva no catálogo com score

### 2. Scheduler

**Responsabilidade**: Escolher conteúdo T-4h antes da janela.

**Estratégias**:
- `BalancedStrategy`: Equilibra qualidade, variedade, quotas
- `QualityFirstStrategy`: Prioriza qualidade (horário nobre)

**Storage**:
```
storage/schedules/
├── schedule_20241127.json
├── schedule_20241128.json
└── history.jsonl
```

**Fluxo**:
1. A cada hora, verifica próximas janelas
2. Se T-4h ≤ janela ≤ T-3h: agenda
3. Aplica estratégia apropriada
4. Filtra conteúdo já usado (últimos 14 dias)
5. Seleciona e salva schedule

### 3. Curator

**Responsabilidade**: IA que aconselha e ajusta (dentro de limites).

**Limites de Segurança**:
- Max 5 mudanças/hora
- Min 75% confiança para agir
- Max 20% de reordenação

**Fluxo**:
1. Analisa schedule antes do download
2. Identifica issues (repetição, falta de música, etc.)
3. Decide: sugerir OU executar
4. Executa se confiança alta e dentro dos limites
5. Registra decisões

**Claude Integration**:
- Análise mais profunda de sequências
- Identificação de padrões monótonos
- Sugestões contextuais

### 4. Downloader

**Responsabilidade**: Baixar conteúdo garantindo HD real.

**Métodos**:
1. **Browser Capture** (primário):
   - Abre página com Playwright
   - Verifica resolução real do player
   - Detecta DRM → aborta
   - Captura evidências (screenshots, logs)

2. **yt-dlp** (fallback):
   - Download direto
   - Filtro de qualidade (720p+)

**Evidências**:
```
downloads/
├── abc123.mp4
├── abc123_screenshot.png
└── abc123_evidence.json
```

### 5. Quality

**Responsabilidade**: Validar e processar qualidade.

**Validações**:
- Resolução mínima (720p)
- Bitrate mínimo (vídeo 2.5mbps, áudio 128kbps)
- Codecs aceitáveis

**Processamento**:
- Remux para MP4 (se necessário)
- Normalização de áudio (-16 LUFS)
- Desentrelaçamento (se necessário)

**Tools**: ffmpeg, ffprobe

### 6. Transmission

**Responsabilidade**: Fila e streaming 24/7.

**Queue**:
- FIFO com buffer target (2h+)
- Metadata: tempo agendado, duração
- Thread-safe (file locking)

**Streamer**:
- ffmpeg RTMP
- Loop contínuo
- Modo emergência se fila vazia

### 7. Learning

**Responsabilidade**: Aprendizado diário (D+1).

**Métricas Observadas**:
- `retention_rate`: Retenção de audiência
- `skip_rate`: Taxa de pulos
- `variety_score`: Variedade percebida
- `quality_score`: Qualidade média

**Ajustes Permitidos**:
- Pesos de temas
- Janelas de tempo
- Thresholds de qualidade

**Proteções**:
- Nunca ajusta identidade core
- A/B testing antes de rollout
- Rollback automático se piorar

### 8. Metrics

**Responsabilidade**: Coletar métricas e expor dashboard.

**Métricas Principais**:
```
buffer_minutes        # Buffer de transmissão
queue_size           # Items na fila
discoveries_today    # Descobertas hoje
downloads_success    # Taxa de sucesso
avg_quality_score    # Qualidade média
stream_active        # Stream ativo?
```

**Dashboard**:
- Flask web UI
- Auto-refresh (10s)
- Saúde geral (0-100%)
- API JSON: `/api/metrics`

## Storage Strategy

**Decisão**: JSON-based (não banco de dados).

**Vantagens**:
- Simples de manter
- Fácil backup (tar.gz)
- Human-readable
- Baixo overhead

**Thread Safety**: File locking (filelock)

**Formato**:
- `.json`: Estruturas completas (schedules, config)
- `.jsonl`: Logs e catálogos (append-only)

## Fluxo Completo

```
1. Discovery (contínuo)
   └─> Salva em catalog/videos.jsonl

2. Scheduler T-4h (a cada hora)
   ├─> Lê catalog
   ├─> Escolhe conteúdo
   └─> Salva schedule

3. Curator (antes download)
   ├─> Analisa schedule
   ├─> Ajusta se confiante
   └─> Registra decisões

4. Download (T-3h)
   ├─> Browser verification
   ├─> yt-dlp download
   └─> Evidências

5. Quality (T-2h)
   ├─> Análise (ffprobe)
   ├─> Validação
   ├─> Processamento (ffmpeg)
   └─> Pronto para fila

6. Queue (T-1h)
   └─> Adiciona à fila

7. Transmission (T-0)
   ├─> Pop da fila
   └─> Stream (ffmpeg RTMP)

8. Learning (D+1 4h)
   ├─> Analisa métricas
   ├─> Sugere ajustes
   └─> A/B test → rollout
```

## Dependências Externas

- **Playwright**: Browser automation
- **yt-dlp**: Download fallback
- **ffmpeg**: Processamento A/V
- **Anthropic API**: Curador IA
- **Flask**: Dashboard web

## Escalabilidade

**Atual**: Single-node, single-stream

**Futuro (se necessário)**:
- Multi-stream: Instâncias paralelas
- Distributed discovery: Workers
- Database: TinyDB → PostgreSQL
- Cache: Redis para hot catalog

## Segurança

**API Keys**: `.env` (não commitado)
**DRM**: Detecta e aborta
**Rate Limiting**: Curator (5/hora)
**Evidências**: Todas as ações registradas

## Configurabilidade

**Tudo via Cartão do Dono**:
- Identidade editorial
- Quotas e regras
- Padrões de qualidade
- Limites de segurança

**Flexível**: YAML human-readable

## Testing

**Current**: Manual
**TODO**: Unit tests, integration tests

## Monitoring

- **Health**: 0-100% (calculado)
- **Alerts**: Buffer crítico, stream down
- **Logs**: Rotacionados (30 dias)

---

**Princípios de Design**:
1. ✅ Economia de storage (planejar sem baixar)
2. ✅ Autonomia com guardrails (IA com limites)
3. ✅ Evidências sempre (auditável)
4. ✅ Graceful degradation (fallbacks)
5. ✅ Simple over complex (JSON > DB)
