---
description: Prepara título, descripción y lista de archivos para armar el commit (no ejecuta el commit)
allowed-tools: Bash(git status:*), Bash(git diff:*), Bash(git log:*), Bash(git branch:*)
---

Prepara el mensaje de commit para los cambios de esta sesión. **No ejecutes `git add`,
`git commit` ni `git push`**: la persona usuaria armará el commit por su cuenta.

## Contexto actual

- Rama: !`git branch --show-current`
- Estado: !`git status --short`
- Resumen de cambios (staged + sin stagear): !`git diff HEAD --stat`
- Últimos commits (para respetar el estilo): !`git log --oneline -8`

## Qué hacer

1. Revisa el contenido real de los cambios (`git diff HEAD`, y los archivos nuevos sin
   seguimiento) antes de redactar. No te bases solo en los nombres de archivo.
2. Limita el análisis a lo modificado **en esta sesión**. Si hay cambios previos que no
   provienen de esta conversación, sepáralos y dilo explícitamente.
3. Responde en español con exactamente este formato:

**Título** (una línea, máx. 72 caracteres, Conventional Commits: `feat:`, `fix:`,
`refactor:`, `chore:`, `docs:`, `test:`, `ci:`; modo imperativo, sin punto final)

```
<título>
```

**Descripción** (en bloque de código para copiar; agrupada por área, con viñetas que
expliquen el *qué* y el *porqué*, no una lista de archivos)

```
<descripción>
```

**Archivos modificados en esta sesión** (tabla con columnas: Archivo · Estado
[nuevo / modificado / eliminado] · Cambio en una línea). Agrupa carpetas completas
(p. ej. `server/**`) cuando sean muchos archivos generados por una misma tarea.

**Antes de commitear** (solo si aplica): advertencias concretas, como archivos que no
deberían subirse (`.env`, credenciales, binarios), `print` de depuración, o cambios
que mezclan temas y convendría dividir en varios commits (en ese caso propón los
títulos de cada commit y qué archivos van en cada uno).

Si no hay cambios, indícalo y no inventes contenido.
