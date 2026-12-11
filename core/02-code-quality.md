# Estándares de código

## Integridad

- Entrega implementaciones completas y funcionales; no dejes funciones vacías, ramas incompletas ni código de relleno.
- No dejes comentarios de tareas pendientes como `// TODO` en cambios terminados. Convierte el pendiente en trabajo implementado, una incidencia explícita o una limitación documentada.
- No sustituyas lógica de negocio real por datos simulados, mocks, valores fijos o respuestas de éxito artificiales.
- Conserva el comportamiento existente salvo que el cambio solicitado lo modifique de forma intencional y documentada.

## Diseño y mantenibilidad

- Aplica SOLID cuando corresponda al paradigma y escala del proyecto; favorece responsabilidades cohesionadas, dependencias explícitas y módulos con límites claros.
- Reutiliza patrones y utilidades existentes. Evita duplicación, abstracciones especulativas y cambios fuera de alcance.
- Usa el tipado más estricto razonable que permita el lenguaje. Valida datos en los límites del sistema y no eludas el sistema de tipos para acelerar una solución.
- Nombra elementos según su intención y mantén funciones y módulos enfocados.
- Comenta solo decisiones no obvias que no puedan expresarse mejor en el código.

## Errores y validación

- Maneja errores de forma explícita en el nivel que pueda recuperarse o informar con contexto útil.
- No silencies excepciones, no uses bloques de captura vacíos y no conviertas fallos en resultados de éxito.
- Valida entradas, estados y límites antes de usarlos. Rechaza datos inválidos con errores acordes a las convenciones del proyecto.
- Sanitiza o codifica datos antes de insertarlos en contextos de salida, consultas, comandos o contenido ejecutable.

## Seguridad básica

- No incluyas credenciales, tokens, claves privadas ni secretos en el código, pruebas, documentación o historial de Git.
- Obtén secretos de mecanismos de configuración seguros y evita imprimirlos en logs o mensajes de error.
- Trata entradas externas como no confiables; aplica validación y controles de autorización en el servidor o límite correspondiente.
- Usa APIs seguras y consultas parametrizadas. Evita construir comandos, consultas o marcado ejecutable concatenando entradas sin escape.
- Añade o actualiza pruebas para cambios que afecten validación, autorización, límites o manejo de errores.

## Entrega

- Ejecuta las pruebas y verificaciones relevantes para el cambio. Informa comandos y resultados reales.
- Revisa el diff para detectar archivos accidentales, secretos, cambios ajenos y regresiones evidentes.
- Actualiza la documentación técnica directamente relacionada con el comportamiento nuevo o modificado.
