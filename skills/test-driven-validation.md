# Habilidad: diseño y validación de pruebas

## Antes de implementar

1. Expresa el comportamiento esperado como criterios observables, incluidos límites, errores y compatibilidad relevante.
2. Inspecciona las pruebas, fixtures y convenciones existentes; usa las herramientas y el runner del proyecto.
3. Diseña pruebas que fallen ante la ausencia del comportamiento y que no dependan de detalles internos innecesarios.
4. Para correcciones, reproduce el defecto con una prueba enfocada antes de cambiar la implementación cuando sea viable.

## Implementación guiada por pruebas

1. Escribe o adapta la prueba mínima que represente el criterio de aceptación.
2. Ejecútala y confirma que falla por la razón esperada; distingue fallos de configuración o infraestructura.
3. Implementa el cambio mínimo para hacerla pasar.
4. Ejecuta la prueba enfocada y luego las pruebas relacionadas con los módulos afectados.
5. Refactoriza sin debilitar las aserciones y vuelve a ejecutar las mismas verificaciones.

## Calidad de las pruebas

- Prueba resultados y contratos públicos: caso normal, límites pertinentes y errores esperados.
- Mantén pruebas deterministas, aisladas y comprensibles; limpia los recursos que creen.
- Usa dobles de prueba solo en límites externos difíciles de controlar. No simules la lógica de negocio que se pretende validar.
- Evita pruebas que solo repitan constantes, getters triviales o detalles de implementación.
- Comprueba explícitamente validación de entradas, propagación de errores y efectos secundarios cuando formen parte del contrato.
- Usa datos representativos, no secretos ni información personal real.

## Validación de entrega

- Ejecuta primero pruebas enfocadas; amplía al conjunto más amplio cuando el cambio o los resultados lo requieran.
- Ejecuta lint, análisis estático, compilación u otras comprobaciones disponibles que cubran el cambio.
- Si una verificación falla, investiga y corrige fallos causados por el cambio; no ocultes el error ni desactives la prueba para obtener un resultado verde.
- Si no puedes ejecutar una verificación, indica el comando, el bloqueo y qué evidencia sí se obtuvo.
- Antes de cerrar, revisa el diff, los criterios de aceptación y cualquier instrucción de prueba manual que el usuario necesite seguir.
