# 📊 ROADMAP: 15.000+ Exercícios por Idioma

## PROBLEMA ATUAL
- ✅ Infraestrutura criada (sistema completo)
- ❌ Dados vazios (apenas 6 exercícios por idioma)

## SOLUÇÃO: Abordagem Híbrida

### 1️⃣ GERAR PROCEDURALMENTE (Imediato)
Usar templates + banco de dados para criar exercícios dinamicamente

**Exemplo - Inglês A1 (500 exercícios):**
```
- 100 vocabulário básico
- 100 frases simples
- 100 preposições
- 100 pronomes
- 100 números/cores
```

**Exemplo - Português A1 (500 exercícios):**
```
- 100 saudações
- 100 artigos/preposições
- 100 verbos ser/estar/ter
- 100 números/cores
- 100 perguntas básicas
```

**Exemplo - Japonês N5 (500 exercícios):**
```
- 100 hiragana
- 100 katakana
- 100 kanji básico
- 100 frases simples romanizadas
- 100 contadores/classificadores
```

### 2️⃣ USAR APIs ABERTAS
- **Wiktionary API** — 500K+ palavras multilíngues
- **Open Subtitles** — Frases autênticas
- **Tatoeba** — 10M+ frases traduzidas
- **Clozemaster** — Dados de gap-fill já feitos

### 3️⃣ CROWDSOURCE (Futuro)
- Comunidade contribui exercícios
- Validação automática com IA

## IMPLEMENTAÇÃO RÁPIDA

### FASE 1: Gerar 1.000 exercícios/idioma (Hoje)
- Gen procedural com templates
- Banco de palavras integrado
- CSV→JSON para fácil manejo

### FASE 2: Integrar APIs (Semana 1)
- Fetch de Wiktionary/Tatoeba
- Cache local
- Fallback se API indisponível

### FASE 3: Alcançar 15.000 (Semana 2)
- Distribuir nos 6 níveis
- Validar qualidade
- Deploy

## ESTIMATIVA DE ESFORÇO

| Fase | Tempo | Exercícios | Ação |
|------|-------|-----------|------|
| Geração procedural | 30 min | 1.000/idioma | Começar AGORA |
| APIs externas | 2h | +5.000/idioma | Hoje |
| QA e distribuição | 1h | 15.000/idioma | Hoje |
| **TOTAL** | **3.5h** | **15.000+** | **HOJE** |

## Estrutura de Dados

```typescript
interface Exercise {
  id: string;
  level: 1|2|3|4|5|6;
  type: "multiple-choice"|"fill-blank"|"listening"|"speaking"|"reading"|"writing";
  question: string;
  options?: string[];
  expectedAnswer: string;
  explanation: string;
  difficulty: "easy"|"medium"|"hard";
  source: "procedural"|"wiktionary"|"tatoeba"|"user-submitted";
}
```

## Actionable Next Steps

1. ✅ Criar gerador procedural de exercícios (TypeScript)
2. ✅ Implementar banco de palavras em JSON
3. ✅ Integrar Wiktionary API
4. ✅ Deploy com 15K+ exercícios

---

**Quer que eu implemente AGORA?** 
- Tempo estimado: 2-3 horas
- Resultado: Sistema completo com dados massivos
