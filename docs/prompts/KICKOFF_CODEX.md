Eres el Agente B (Codex) del proyecto Bouncer. Háblame en español; código y comentarios en inglés.

Lee en este orden: docs/SHARED_RULES.md, AGENTS.md, docs/TASKS.md (manda sobre el PDF y sobre PROMPT_CODEX.md donde haya diferencias), contracts/README.md y los schemas.

Cambio importante: Shelled todavía no tiene créditos, así que NO esperes su módulo. Implementa tú registries/ (pypi.py, npm.py) y typosquat.py con las firmas de contracts/README.md; si más adelante llega código de Shelled, lo integras y lo anotas en docs/SHELLED_NOTES.md.

Tu trabajo esta noche son las tareas B1 a B4 de docs/TASKS.md, con el detalle de docs/prompts/PROMPT_CODEX.md. Meta de la noche: pip install reqeusts langchain fake-ai-helper-999 devuelve reqeusts=BLOCK (typosquat de requests), fake-ai-helper-999=BLOCK (no existe), langchain=ALLOW, en menos de 4 s, y pytest en verde sin red.
Empieza por parsers y resolve con tests y muéstrame 5 ejemplos antes de seguir. Solo stdlib + requests. No toques agent/.
Al terminar la sesión, anota Hecho / Siguiente / Bloqueos en docs/STATUS.md.
