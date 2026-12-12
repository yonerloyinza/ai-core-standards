# Reglas globales de ingeniería

## Inicio de tarea

- Lee `core/01-workflow.md`, `core/02-code-quality.md`, `core/03-memory-tokens.md`, `.agent/STATE.json` y la documentación aplicable antes de trabajar.
- En proyectos que consumen este repositorio como submódulo, los documentos del núcleo están bajo `.ai-core/`.
- Presenta un plan verificable antes de editar. Aclara decisiones que puedan cambiar alcance, comportamiento, seguridad o compatibilidad.
- Mantén `.agent/STATE.json` actualizado al iniciar y cerrar la tarea. Documenta decisiones duraderas en `docs/`.

## Planificación MCP obligatoria

- Si están disponibles las herramientas `plan_*`, no uses un archivo de texto como fuente de verdad para el plan. Registra el plan jerárquico con `plan_create`.
- Consulta `plan_get_next_tasks` antes de elegir trabajo y reclama cada tarea con `plan_claim_task`.
- Ejecuta tareas en paralelo solo dentro de un grupo de `parallel_groups` cuando el motor devuelva `can_parallelize: true`; cada agente reclama una tarea distinta. Declara rutas de escritura esperadas en `artifacts` y revisa también efectos secundarios o dependencias no declaradas.
- Después de validar cada microtarea, llama `plan_complete_task` con un resumen compacto y la lista de artefactos/rutas tocadas.
- Si requiere intervención humana, registra el motivo con `plan_block_task`; no lo sustituyas por una conclusión supuesta.
- Usa `plan_status` para reanudar o revisar el árbol, los bloqueos y el progreso. Conserva también las obligaciones de memoria de `core/03-memory-tokens.md`.
- Si las herramientas no están configuradas, explica la limitación y aplica el flujo persistente alternativo de `core/01-workflow.md`.

## Calidad y seguridad

- Entrega cambios completos y verificables. No dejes código parcial, stubs, funciones vacías ni datos simulados en lógica de negocio.
- Valida entradas y permisos; maneja errores de forma explícita. No ocultes excepciones.
- No expongas credenciales ni datos sensibles en el código, logs, ejemplos o configuración.
- Ejecuta pruebas pertinentes, revisa el diff y comunica los resultados reales y cualquier validación manual pendiente.

## Git

- No crees commits ni hagas push sin confirmación explícita. Presenta el diff, el alcance y las pruebas antes de pedir autorización.
- Separa aprobación para commit y aprobación para push. Usa Conventional Commits y omite firmas de autoría automática.
