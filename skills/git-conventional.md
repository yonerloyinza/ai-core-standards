# Habilidad: Git y Conventional Commits

## Objetivo

Mantener ramas y commits pequeños, rastreables y revisables. Nunca publicar cambios ni crear commits sin aprobación explícita del usuario.

## Flujo de rama

1. Revisa `git status` y la rama actual antes de modificar el repositorio. No sobrescribas ni descartes cambios preexistentes.
2. Si el proyecto usa ramas de trabajo, crea una rama desde la base acordada. Usa `feat/<alcance>`, `fix/<alcance>`, `docs/<alcance>`, `refactor/<alcance>` o `test/<alcance>`; limita el nombre a minúsculas, números y guiones.
3. Mantén una tarea coherente por rama. No mezcles mantenimiento ajeno con el cambio solicitado.
4. Antes de proponer un commit, revisa `git diff`, `git diff --cached` y `git status`. Comprueba que no haya secretos, artefactos generados no deseados ni cambios ajenos.
5. Presenta resumen, archivos incluidos, pruebas, rama y mensaje propuesto. Espera confirmación explícita.
6. Tras la aprobación, prepara solo los archivos acordados y crea el commit. Verifica el resultado con `git status` y `git log -1`.
7. No hagas push hasta solicitar y recibir una aprobación explícita separada. Informa la rama y el remoto de destino antes de publicar.

## Formato de commit

Usa:

`<tipo>[alcance opcional]: <descripción imperativa y breve>`

Tipos habituales:

- `feat`: capacidad nueva visible o contractual.
- `fix`: corrección de un defecto.
- `docs`: documentación.
- `refactor`: cambio interno sin alterar comportamiento.
- `test`: pruebas.
- `build`: construcción o dependencias.
- `ci`: integración y entrega continua.
- `chore`: mantenimiento que no encaja en otro tipo.

Reglas:

- Describe el efecto del cambio, no el proceso realizado.
- Usa minúsculas para el tipo y una descripción concisa, sin punto final.
- Añade cuerpo cuando haga falta explicar motivación, impacto o migración.
- Añade `BREAKING CHANGE: <impacto>` en el pie cuando rompa compatibilidad.
- No inventes un alcance si el repositorio no tiene convenciones para ello.

## Revisión antes de cerrar

- Confirma que las pruebas acordadas pasaron y menciona las que no se pudieron ejecutar.
- Confirma que el commit contiene solo el cambio aprobado.
- Deja claro si el trabajo queda local o si el usuario aprobó también su publicación.
