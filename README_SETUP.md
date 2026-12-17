# Conectar Merry Shipmas a Claude Code y Codex (Windows + VS Code)

Carpeta: Documentos\merryshipmas\bouncer

## 0. Abrir
En VS Code: Archivo > Abrir carpeta > Documentos\merryshipmas\bouncer
(Los archivos .mcp.json y .codex\config.toml ya estan listos.)

## 1. Claude Code
1. Abre la terminal de VS Code en esta carpeta y ejecuta: claude
2. Claude Code pregunta si apruebas el servidor "merryshipmas" del .mcp.json -> acepta.
3. Dentro de Claude Code escribe /mcp, elige merryshipmas > Authenticate y entra con la MISMA cuenta de app.merryshipmas.com.
4. Pidele: "Llama a ms_next_step con {"project":"bouncer-is-it-safe-to-install"}".

Alternativa por comando (a nivel usuario):
  claude mcp add --transport http merryshipmas https://app.merryshipmas.com/api/mcp

## 2. Codex
1. En esta carpeta ejecuta: codex
   (si pregunta si confias en el proyecto, di que si, para que lea .codex\config.toml)
2. Autentica: codex mcp login merryshipmas   (entra con la misma cuenta)
3. Verifica con: codex mcp list
4. Pidele lo mismo: llamar a ms_next_step con el proyecto bouncer-is-it-safe-to-install.

Alternativa por comando (a nivel usuario):
  codex mcp add merryshipmas --url https://app.merryshipmas.com/api/mcp

## 3. Hooks de notificacion
Opcionales. No se instalaron. Omitelos salvo que los quieras.

## 4. Comprobar
Ambos agentes deben listar el proyecto "bouncer-is-it-safe-to-install". Si ves otro o ninguno, avisa.
