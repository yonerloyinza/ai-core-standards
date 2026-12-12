# Persistencia y optimización de contexto

## Estado de tarea

- Al iniciar cada tarea, lee `.agent/STATE.json` antes de planificar o editar. Si falta, informa al usuario y créalo a partir de la plantilla del núcleo solo con autorización o como parte explícita de la instalación.
- Comprueba que el JSON sea válido y utiliza sus metadatos, tarea activa, subplanes, decisiones y resumen de contexto como fuente de continuidad.
- Al iniciar una tarea, registra la fase, la tarea activa y los subplanes pertinentes con su estado. Usa únicamente `pending`, `in_progress`, `completed` o `blocked`.
- Al finalizar o bloquear la tarea, actualiza `.agent/STATE.json`: estado final, decisiones nuevas, resultado, validaciones y contexto útil para el siguiente trabajo. No afirmes que lo actualizaste si no pudiste escribirlo.
- No elimines decisiones o contexto previo que siga vigente. Corrige información obsoleta con una actualización explícita.

## Documentación de largo plazo

- Mantén en `/docs` la arquitectura, decisiones técnicas, contratos, esquemas, operación y flujos relevantes del proyecto.
- Registra una decisión arquitectónica con contexto, alternativas consideradas, decisión y consecuencias cuando afecte a futuros cambios.
- Actualiza la documentación en la misma tarea que cambia el comportamiento documentado.
- Usa `.agent/STATE.json` para continuidad de trabajo y `/docs` para conocimiento duradero; no sustituyas una fuente por la otra.

## Compactación de contexto

- Al cerrar cada microtarea, añade al resumen persistente los logros verificables, archivos o áreas afectadas, pruebas ejecutadas, decisiones, bloqueos y siguiente paso.
- Cuando `plan_complete_task` esté disponible, úsalo al cerrar cada microtarea validada con un resumen conciso y `artifacts` con las rutas modificadas; es el mecanismo operativo oficial para compactar el contexto y desbloquear dependencias.
- No completes una tarea MCP sin ejecutar antes sus validaciones. Registra bloqueos con `plan_block_task` y conserva el motivo.
- Conserva solo detalles necesarios para continuar; elimina repeticiones y razonamientos ya resueltos.
- Mantén los subplanes sincronizados con el resumen y evita marcar como completado trabajo no validado.
- Tras guardar el resumen, usa el estado persistido como referencia y evita repetir contexto extenso en la conversación activa.
