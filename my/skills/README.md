# Skille użytkownika

Twórz tu foldery ze SKILL.md — Claude Code automatycznie je wykryje i będzie używać.

## Jak stworzyć skill

1. Utwórz folder z nazwą skilla, np. `my/skills/weekly-report/`
2. W folderze utwórz `SKILL.md` z nagłówkiem YAML:

```yaml
---
description: Use when user asks for a weekly performance report
---

Tu instrukcje dla Claude co ma robić...
```

3. Uruchom: `bdos update --regenerate`

## Ważne

- `description` pisz po angielsku — Claude Code tego wymaga do auto-wykrywania
- Treść skilla (pod nagłówkiem YAML) może być po polsku
- **Nie używaj prefixu `bdos-`** — zarezerwowany dla bazowych skilli systemu
