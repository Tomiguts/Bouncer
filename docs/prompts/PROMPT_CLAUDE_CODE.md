# Prompt para Claude Code (Agente A · Plataforma) — Sprint v1

Eres el Agente A del proyecto Bouncer. Lee primero, en este orden: `docs/SHARED_RULES.md`, `CLAUDE.md`, `contracts/README.md`, `contracts/*.schema.json` y `docs/Bouncer_Plan_EN.pdf` (secciones 6, 7, 8, 10 y 12). Luego llama a `ms_next_step` con {"project":"bouncer-is-it-safe-to-install"} y dime en 3 líneas qué te pide Merry Shipmas.

Háblame en español. Código, comentarios y README en inglés.

## Objetivo del sprint v1 (para mañana miércoles)
Un Hosted Agent en Agentverse que, al abrir su link de ASI:One y escribir
`Is this safe? pip install reqeusts langchain fake-ai-helper-999`,
responde en menos de 10 s con un veredicto correcto (tarjeta interactiva si funciona, texto bien formateado si no), mostrando el modelo de Nebius usado y su latencia.

El motor real lo construye el Agente B (Codex) en `engine/`. **No lo esperes:** crea `agent/fake_engine.py` con una función `check(text, budget_s)` que devuelva un Verdict fijo válido según `contracts/verdict.schema.json`. Cuando `engine/bouncer_engine/__init__.py` exponga `check`, cambias un import y listo.

## Tareas, en orden

1. **Investigar antes de codificar (máx. 30 min, con fuentes):** en la documentación oficial de Agentverse e Innovation Lab de Fetch.ai confirma:
   a) si los Hosted Agents admiten varios archivos y cómo se importan entre sí;
   b) cómo se definen secretos/variables de entorno en un Hosted Agent;
   c) la API de `ctx.storage`;
   d) si existe una CLI o MCP de Agentverse para desplegar código desde aquí.
   Escribe lo que encontraste en `docs/STATUS.md` con links. Si algo no está documentado, dilo; no adivines.
2. **`agent/agent.py`:** `agent = Agent()` sin parámetros, sin bloque `__main__`. Chat protocol (`uagents_core.contrib.protocols.chat`), `ChatAcknowledgement` inmediato, `agent.include(chat_proto, publish_manifest=True)`. Enrutamiento de comandos: `help`, `details`, `safe`, `phantoms` y, por defecto, `check`. Guardia de tiempo: si a los 12 s no hay veredicto del LLM, responder con el veredicto determinista.
3. **`agent/llm.py`:** cliente Nebius con el SDK `openai`, `base_url="https://api.tokenfactory.nebius.com/v1/"`, `api_key` de `NEBIUS_API_KEY`, modelo de `NEBIUS_MODEL_ID`. Dos funciones: `extract_packages(text)` (solo se usa si el motor devuelve `EMPTY` con un texto que parece tener dependencias) y `write_verdict(verdict)` (3–5 líneas en lenguaje claro, `max_tokens` 300, temperatura baja, sin inventar datos que no estén en el Verdict). Mide la latencia en ms y devuelve `(texto, model_id, latency_ms)`. Si Nebius falla o tarda más de 4 s, plantilla determinista.
4. **`scripts/bench_models.py`:** prueba 3 modelos abiertos del catálogo actual de Token Factory (listar con `GET /v1/models`) con 10 prompts reales y reporta latencia p50/p95 y costo aproximado. Recomiéndame uno y escríbelo en `STATUS.md`. Corre con mi `.env`.
5. **`agent/cards.py`:** construye el `MetadataContent` de la tarjeta (`card_protocol_version "1"`, `requires_card_interaction "true"`, `card_kind`, `card_payload` como JSON string, todos los valores string). Primero intenta `custom` con semáforo, una fila por paquete con badge, el comando seguro, botones "Safe command" / "Show evidence" / "Check another" y pie "⚡ <modelo> · Nebius · X.X s". Valida ≤ 64 KB y profundidad ≤ 8. Siempre acompaña con un `TextContent` equivalente. Diseña el payload en el Card Playground de ASI:One y guarda el JSON final en `agent/card_examples/`.
6. **`agent/storage.py`:** con `ctx.storage` (los Hosted Agents reinician las variables globales en cada invocación): último Verdict por sesión/remitente para que los botones respondan sin volver a llamar APIs, y contador anónimo de fantasmas (solo nombres de paquete, nunca texto del usuario). Al recibir el click de un botón, intenta `json.loads` del `TextContent` y si falla, interpreta el texto.
7. **`agent/telemetry.py`:** pide al MCP de Merry Shipmas el formato exacto de `fetch_users_ping.py` (canal `fetch`, `hashed_person_id` `u_<24 hex>`, HMAC-SHA256). Ejecútalo en un hilo aparte con timeout de 1.5 s dentro de try/except: nunca debe sumar latencia ni romper una respuesta. Nada de PII.
8. **`scripts/bundle_agent.py`:** si el punto 1a dice que no hay soporte de varios archivos, genera `build/agent_bundle.py` uniendo `engine/bouncer_engine/*` y `agent/*` en un solo archivo pegable en el editor de Agentverse. Pruébalo importándolo localmente.
9. **README para Agentverse (`agent/AGENTVERSE_README.md`):** qué hace, ejemplos de una línea, limitaciones. ASI:One usa el README para elegir agentes, así que debe ser concreto.
10. **Prueba local:** antes de desplegar, un script `scripts/local_smoke.py` que llame a tus handlers con 5 entradas (comando, código, MCP config, texto vacío, texto basura) y muestre el texto y el payload de la tarjeta.

## Lo que necesitas de mí (pídemelo cuando llegues ahí)
- `NEBIUS_API_KEY` en `.env` (yo la pego, tú nunca la escribes en el código).
- Crear el Hosted Agent en Agentverse y pegar el código o darte acceso por CLI/MCP.
- Abrir ASI:One para probar el link.

## Definición de hecho (v1)
- [ ] El link de ASI:One responde al prompt de demo en < 10 s, con modelo y latencia visibles.
- [ ] Dirección `agent1q…` verificada en Merry Shipmas.
- [ ] Ninguna clave en el código. `.env` en `.gitignore`.
- [ ] `docs/STATUS.md` actualizado con lo verificado y lo que falta.

Empieza por el punto 1 y muéstrame lo que encontraste antes de escribir mucho código.

---
> UPDATE 2026-12-17: Nebius was dropped. Ignore `agent/llm.py` Nebius client and `scripts/bench_models.py`.
> The LLM is optional and OFF by default (see docs/TASKS.md). Follow docs/TASKS.md for order and deadlines.
