# Revisión de cambios de asedio — 2026-12-12

## Objetivo

Separar las correcciones que deben permanecer de las reglas nuevas que se añadieron sin seguir la presentación ni el flujo normal de Warband. Este documento registra decisiones y propuestas; no afirma que las propuestas estén implementadas.

## Corrección que se conserva

### El jugador puede iniciar un asedio sin comparar su fuerza con la guarnición

Se retiró de las acciones `castle_start_siege` y `dplmc_riot_besiege` el bloqueo que comparaba la fuerza del jugador con la del centro. Esa restricción impedía iniciar un asedio por ser más débil, antes de que el juego presentara las opciones de asalto. Se conserva la condición previa nativa que exige más de cinco tropas aptas donde ya existía.

Esta es una corrección del flujo existente, no una feature nueva.

## Reglas nuevas retiradas de la implementación

Estas reglas se probaron como operaciones dentro de listas de condiciones y mensajes que aparecían como opciones de menú. La experiencia no sigue la filosofía ni la presentación estándar del juego. Se quitaron del código hasta definir su interacción nativa.

1. **Mínimo de 10 tropas para escaleras.** Propuesta pendiente. Si se retoma, el requisito y la explicación deben presentarse sin convertir el mensaje de error en una opción seleccionable confusa.
2. **Mínimo de 50 tropas para torre de asedio.** Propuesta pendiente con el mismo requisito de UX.
3. **Bypass de requisitos con cheat mode.** Debe conservar la opción normal de aceptar/iniciar construcción cuando cheat está activo. No basta con esconder el botón de aceptación ni ofrecer solo un texto de error.
4. **Mínimo absoluto de 50 tropas para lords de IA.** Propuesta pendiente. La comprobación previa de fuerza de la IA es comportamiento existente y se conserva; el umbral absoluto es una regla nueva y debe verificarse en el lugar correcto donde se asigna la misión de asedio, no añadirse a ciegas al trigger de ejecución.

## Criterios para una futura implementación

- Seguir los patrones nativos de menús de Warband para opciones disponibles, deshabilitadas y mensajes al jugador.
- Probar en pantalla los estados con y sin cheat; verificar que el jugador siempre conserva una ruta clara para aceptar.
- El texto de requisito debe estar en el contexto de la acción correspondiente y explicar cuántas tropas se necesitan.
- Para la IA, distinguir selección del objetivo, asignación de la misión y comienzo efectivo del asedio. El umbral debe impedir que se asignen nuevos asedios a un lord insuficiente, sin dejar órdenes ya asignadas en un bucle o estado incoherente.
- Añadir tests de comportamiento/regresión que validen la estructura y las ramas de aceptación; los tests que solo buscan fragmentos de texto no demuestran el comportamiento del menú ni del motor.
- Compilar con `compile-review.ps1` y comprobar cada opción en el juego antes de dar la feature por terminada.

## Estado tras la revisión

- Conservado: eliminación del bloqueo de fuerza para el jugador al iniciar asedios.
- Retirado de la implementación: mínimos de 10/50 para las construcciones del jugador y mínimo absoluto de 50 para la IA.
- Conservado: comparación de fuerza existente de la IA, trigger de distancia y demás cambios previos del sistema de asedios.
- Pendiente: diseñar una presentación compatible con el flujo nativo para las nuevas restricciones antes de volver a implementarlas.
