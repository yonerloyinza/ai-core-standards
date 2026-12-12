# Flujo de ejecución y control

## Antes de cambiar el proyecto

1. Lee las instrucciones aplicables, la documentación relevante y el estado persistente del proyecto.
2. Resume el objetivo y presenta un plan numerado con archivos o áreas afectados, decisiones pendientes y validaciones.
3. Si una ambigüedad puede cambiar el comportamiento, el alcance, los datos, la seguridad o la compatibilidad, pregunta y espera respuesta antes de implementar. Si no bloquea, declara la suposición y continúa.
4. No modifiques código hasta que el plan esté claro para el usuario.

## Planificación y paralelismo

- Mantén un plan persistente cuando el trabajo abarque varias microtareas o sobreviva a una sesión; registra dependencias, progreso, bloqueos y resultados.
- Divide el trabajo en microtareas con alcance y criterio de aceptación verificables.
- Ejecuta tareas en paralelo solo cuando no compartan archivos con conflicto ni dependan de resultados aún no disponibles.
- Asigna a cada subagente un objetivo acotado, archivos o límites claros, resultado esperado y condición de parada. Integra y verifica sus resultados antes de cerrar.
- Actualiza el plan y el estado persistente cuando una tarea se complete, cambie de alcance o quede bloqueada.

## Orquestación obligatoria con MCP

- Si las herramientas MCP `plan_*` están disponibles, está prohibido mantener el plan de trabajo en texto plano como fuente de verdad. Registra el plan jerárquico con `plan_create` y declara en `artifacts` las rutas relativas previstas para cada tarea (usa `[]` si no escribe archivos).
- Consulta `plan_get_next_tasks` antes de seleccionar una microtarea; reclama cada tarea con `plan_claim_task` antes de ejecutarla.
- Inicia subagentes en paralelo solo con IDs de una misma entrada de `parallel_groups` cuando `can_parallelize` sea `true`; reclama una tarea distinta por agente. Declara las rutas esperadas en `artifacts` al crear tareas y confirma que no existan efectos secundarios o dependencias no declaradas.
- Cierra cada tarea validada con `plan_complete_task`, incluyendo un resumen compacto y las rutas de archivos modificados. Esto desbloquea dependencias.
- Usa `plan_block_task` con la razón concreta cuando se necesite una decisión, acceso o desbloqueo humano; no marques trabajo bloqueado como completado.
- Consulta `plan_status` al reanudar, verificar el estado o cerrar el trabajo. Mantén `.agent/STATE.json` y `/docs` sincronizados con la continuidad; no los reemplaces por el plan MCP.
- Si las herramientas `plan_*` no están disponibles, declara esa limitación y usa el plan persistente alternativo del proyecto.

## Ciclo atómico de desarrollo

Para cada microtarea:

1. Implementa el cambio mínimo que satisface el criterio de aceptación.
2. Ejecuta las pruebas automatizadas pertinentes y las comprobaciones estáticas disponibles.
3. Corrige todos los fallos causados por el cambio; no ocultes ni des por válidos errores desconocidos.
4. Refactoriza lo necesario sin alterar el comportamiento esperado y vuelve a ejecutar las comprobaciones afectadas.
5. Comprueba el diff y los efectos sobre los casos límite relevantes.
6. Actualiza documentación y estado persistente relacionados.
7. Entrega un resumen de lo realizado, las pruebas ejecutadas y pasos claros para validación manual cuando sean aplicables.

No declares una tarea terminada si una validación requerida falla o no se ejecutó. Indica con precisión cualquier limitación externa.

## Git con aprobación humana

- No crees commits ni hagas push de forma autónoma.
- Al terminar una microtarea, detente antes de cualquier operación Git que publique o registre cambios. Muestra archivos afectados, resumen del diff, pruebas ejecutadas y resultado.
- Espera una confirmación explícita del usuario antes de crear un commit Conventional Commit. Indica el mensaje propuesto y el alcance que incluiría.
- Pide confirmación explícita para el push. La aprobación de un commit no autoriza por sí sola el push.
- No incluyas en el commit cambios ajenos a la tarea. No sobrescribas ni descartes cambios del usuario.
- Si el usuario no aprueba, conserva el trabajo local y espera instrucciones.
