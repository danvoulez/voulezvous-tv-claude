# VVTV — TV 24/7 Autônoma

Sistema de transmissão contínua que se programa, curadoria e opera de forma autônoma.

## 🎯 Visão

A VVTV é uma "TV 24/7" que se programa sozinha. Ela procura conteúdo, planeja a grade, baixa no momento certo, dá um trato de qualidade e transmite sem parar.

## 🔄 Fluxo de Operação

1. **Descobrir e Catalogar** — Pesquisa vídeos/músicas e salva apenas metadados
2. **Escolher T-4h** — 4 horas antes da janela, escolhe o que vai ao ar
3. **Curador Vigilante (IA)** — Revisa, sugere e ajusta quando confiante
4. **Baixar com Browser Real** — Captura HD real via automação de navegador
5. **Tratamento de Qualidade** — Remux, normalização de áudio, validação
6. **Fila e Transmissão** — Mantém ritmo 24/7 com quotas e variedade
7. **Aprendizado D+1** — Micro-ajustes baseados em métricas com teste A/B

## 📁 Estrutura

```
vvtv/
├── core/           # Motor principal e orquestração
├── discovery/      # Catalogação de conteúdo
├── scheduler/      # Planejamento T-4h
├── curator/        # IA vigilante (sugestões/ajustes)
├── downloader/     # Captura via browser automation
├── quality/        # Processamento e validação
├── transmission/   # Fila e streaming 24/7
├── learning/       # Aprendizado D+1 com A/B testing
├── config/         # Cartão do Dono e regras
├── metrics/        # Painéis e alertas
└── storage/        # Catálogo e evidências (JSON)
```

## 🚀 Início Rápido

```bash
# Instalar dependências
pip install -r requirements.txt

# Configurar Cartão do Dono
cp config/owner_card.example.yaml config/owner_card.yaml
# Editar config/owner_card.yaml com suas regras

# Iniciar sistema
python -m vvtv.core.engine

# Visualizar métricas
python -m vvtv.metrics.dashboard
```

## 🎛️ Cartão do Dono

Define a identidade editorial da TV:
- Palavras-chave e temas
- Quotas (música, documentário, etc.)
- Janelas de programação
- Padrões de qualidade
- Limites de repetição

Ajuste mensal (no começo, quinzenal).

## 🤖 Autonomia

**Se você sumir 2 meses, a TV continua:**
- Gerando planos e transmitindo
- Curador fazendo ajustes dentro dos limites
- Autopilot com micro-mudanças seguras (teste A/B)
- Mudanças editoriais grandes aguardam seu retorno

## 📊 Métricas de Sucesso

- Transmissão sem interrupções
- Qualidade consistente (áudio, vídeo)
- Variedade percebida
- Retenção crescente
- Mínima intervenção manual

## 🛡️ Garantias de Qualidade

- Play antes de baixar (HD real)
- Aborto em sites com DRM forte
- Validação de áudio e vídeo
- Registro completo de evidências
- IA com limites e fallback seguro

## 📝 Licença

Proprietário
