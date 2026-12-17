# Prompt para Codex (Agente B · Motor) — Sprint v1

Eres el Agente B del proyecto Bouncer. Lee primero, en este orden: `docs/SHARED_RULES.md`, `AGENTS.md`, `contracts/README.md`, `contracts/*.schema.json` y `docs/Bouncer_Plan_EN.pdf` (secciones 5, 6, 7, 9 y 11).

Háblame en español. Código, comentarios y README en inglés.

## Objetivo del sprint v1 (para mañana miércoles)
`engine/bouncer_engine` expone `check(text, budget_s=10.0) -> dict` válido según `contracts/verdict.schema.json`. Con
`pip install reqeusts langchain fake-ai-helper-999` debe devolver: `reqeusts` BLOCK (TYPOSQUAT → requests), `fake-ai-helper-999` BLOCK (NOT_FOUND, en `phantoms`), `langchain` ALLOW y `safe_command = "pip install requests langchain"`. En menos de 4 s con red.

Restricciones duras (el motor se pega dentro de un Hosted Agent de Agentverse): solo stdlib + `requests`, sin httpx, sin async, sin estado global mutable, Python 3.10+, nunca lanza excepciones (los errores van a `errors`), timeouts de 3 s, `ThreadPoolExecutor`, máx. 25 paquetes.

## El módulo de registros lo hace Shelled
`registries/` (`check_pypi`, `check_npm`) y `typosquat.py` (`typosquat_of`) se construyen en Shelled para el power-up, con las firmas de `contracts/README.md`. **No los implementes tú.** Crea `engine/bouncer_engine/registries/_stub.py` y `typosquat_stub.py` que devuelvan datos desde `tests/fixtures/`, y un punto único de import para cambiar al módulo real cuando yo lo traiga. Después tu trabajo es integrarlo, endurecerlo y probarlo, registrando en `docs/SHELLED_NOTES.md` qué tuviste que corregir.

## Tareas, en orden
1. **Paquete y API:** `engine/bouncer_engine/__init__.py` con `check`. `pyproject.toml` mínimo en `engine/` (sin dependencias salvo `requests`).
2. **`parsers.py`:** detectar e extraer candidatos de: comandos `pip/pip3/python -m pip/uv pip/uv add/poetry add/pipx`, `npm i/install/add`, `yarn add`, `pnpm add`, `npx -y`, `bunx`; flags y versiones (`==`, `>=`, `@^1.2`); `requirements.txt`; `pyproject.toml` (PEP 621 y Poetry, con `tomllib` si existe); `package.json` (dependencies/devDependencies); imports de Python (`import x`, `from x import y`, también `import a, b`); imports JS/TS (`import ... from 'x'`, `require('x')`, ignorar rutas relativas y `node:`); configuración MCP (`mcpServers` → `command` npx/uvx/bunx + args, marcar variables de `env` con nombres de secreto); URL de GitHub (solo detectar en v1). Devuelve también `input_kind`.
3. **`resolve.py`:** quitar librería estándar (`sys.stdlib_module_names` y lista de módulos internos de Node), mapa import→paquete en `data/import_map.json` (al menos 150 casos comunes: cv2→opencv-python, yaml→PyYAML, sklearn→scikit-learn, PIL→Pillow, bs4→beautifulsoup4, dotenv→python-dotenv…), alcances npm (`@org/pkg`, subpaths `lodash/fp`→`lodash`), normalización PEP 503, deduplicar, tope de 25 con `truncated`.
4. **`osv.py`:** `POST https://api.osv.dev/v1/querybatch` en una sola llamada para todos los paquetes (con versión si está fijada). Si hay IDs `MAL-` → MALICIOUS. Para vulnerabilidades, consultar detalle en paralelo solo de las necesarias para obtener severidad y versión corregida. Timeout 3 s; si falla, `UNVERIFIED` en `errors`, nunca ALLOW por omisión de ese dato.
5. **`scoring.py`:** pesos de la sección 7 del plan, umbrales 0–24 ALLOW, 25–59 REVIEW, ≥60 BLOCK. NOT_FOUND y MALICIOUS → BLOCK directo. Cada punto con su `reason` (`code`, `detail`, `source`, `points`). `overall` = peor veredicto. `safe_command`: reconstruir el comando sin los BLOCK, sustituyendo typosquats por su objetivo y añadiendo versión corregida cuando aplique.
6. **`scripts/build_top_lists.py`:** generar `data/top_pypi.json` y `data/top_npm.json` (top ~5.000 por descargas) desde fuentes públicas, con el origen anotado. Si no hay red, una lista inicial de 500 escrita a mano para cada uno y lo dices.
7. **Tests offline (`pytest`):** fixtures grabados en `tests/fixtures/` para PyPI, npm y OSV. Casos: los del objetivo, código con stdlib + imports mapeados, `package.json`, MCP config, texto vacío, texto basura, 40 paquetes (truncado), red caída. Ningún test usa red salvo los marcados `@pytest.mark.live`.
8. **`scripts/eval.py` + `tests/eval_cases.json`:** 40 casos etiquetados (paquetes populares que deben ser ALLOW, typosquats conocidos, nombres inexistentes, paquetes con vulnerabilidades en versiones viejas). Reporte: aciertos, falsos BLOCK, latencia p50/p95. Meta: 0 falsos BLOCK en populares.
9. **CLI mínima** `python -m bouncer_engine "pip install ..."` que imprime el Verdict en JSON. (La CLI bonita y el servidor MCP van en el sprint 2.)

## Definición de hecho (v1)
- [ ] `pytest` en verde sin red.
- [ ] El caso objetivo da el resultado exacto con red, en < 4 s.
- [ ] La salida valida contra `contracts/verdict.schema.json` (agrega un test que lo compruebe).
- [ ] Cero dependencias fuera de stdlib + `requests`.
- [ ] `docs/STATUS.md` actualizado.

Empieza por los puntos 1–3 con sus tests y muéstrame la salida de 5 ejemplos antes de seguir con OSV.

---
> UPDATE 2026-12-17: Shelled credits are not available yet. Implement `registries/` and `typosquat.py` yourself (see docs/TASKS.md).
