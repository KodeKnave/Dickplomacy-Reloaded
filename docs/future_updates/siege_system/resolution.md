# Siege System — Resolución de Specs

**Fecha:** 2026-09-04
**Estado:** Análisis de implementación. No se modificó nada en `source/`.
**Propósito:** Para cada spec de `siege_system_specs.md`, listar archivos exactos a tocar, slots/opcodes, valores numéricos concretos, dependencias, riesgos y orden sugerido.

> **Convención del proyecto (recordatorio del workflow 1×1):** Cada spec se implementa en pasos chicos: backup → edit chico → `compile.bat` → probar en juego → pedir go-ahead. No big-bang.
> **Reglas de save-compat:** Los slots nuevos se **agregan al final** del bloque existente en `module_constants.py`, nunca en el medio. Los globals nuevos se **agregan al final** de `variables.txt`. Cualquier re-ordenamiento rompe saves existentes (ver `docs/updates/project_structure/feature_workflow.md`).

---

## Spec 1 — `process_sieges.py` con cálculo de días de comida (sección 2.1)

### Objetivo
Reemplazar la fórmula fija de consumo (`script_center_get_food_consumption` retorna 500/50 + addons de prosperidad/garrison) por una fórmula que además considere:
1. **Prosperidad del centro** (ya lo hace parcialmente, ver punto "ya implementado").
2. **Tamaño de la guarnición** (ya lo hace parcialmente).
3. **Upgrades del centro** (Pendiente: Armería, Almacén de provisiones, Defensas — ver specs 2 y 3).
4. **Bloqueo de circunvalación** (`slot_center_blockaded`, ya existe en Brytenwalda pero no en Dickplomacy: ver spec 9 del overview).

### Estado actual (delta)
`source\scripts\process_sieges.py:100-108` llama a `script_center_get_food_consumption` y resta 1 día de comida. La comida que se va a 0 ya dispara el `10% wound` (línea 105-107).

`source\scripts\center_get_food_consumption.py:26-75` ya implementa parte de la fórmula: base 500 town / 50 castle, escalado por garrison (>150 castle, >380 town) y por prosperity (solo towns, prosperity > 50 → mult con `+75`).

### Archivos a crear / modificar
- **Modificar** `source\scripts\center_get_food_consumption.py` — extender con:
  - Bloqueo de circunvalación: si `slot_center_blockaded == 1`, multiplicar consumo por 1.5 (TBD a tunear).
  - Hooks de los slots nuevos (placeholder por ahora, ver specs 2 y 3):
    - `slot_center_has_almacen_provisiones` → resta consumo (más días = menos consumo diario).
    - `slot_center_has_armeria` → no toca food, pero se invierte en spec 2.
    - `slot_center_has_defensas` → no toca food, ver spec 2.
- **Modificar** `source\simple_triggers\process_sieges.py` — sin cambios de fórmula (la fórmula vive en `center_get_food_consumption`). El trigger ya corre diario vía el sistema de scripts. Verificar que el interval sigue siendo 24h (`module_simple_triggers.py` busca el registro que llama `process_sieges`).
- **Modificar** `source\module_constants.py` — agregar (al final, ver regla de save-compat):
  - `slot_center_blockaded = 215` (placeholder, elegir el siguiente slot libre).
  - `slot_center_has_armeria = 216` (placeholder).
  - `slot_center_has_almacen_provisiones = 217` (placeholder).
  - `slot_center_has_defensas = 218` (placeholder).
  - Constantes numéricas: `siege_base_consumption_castle = 50`, `siege_base_consumption_town = 500` (extraer los literales).
  - `siege_blockade_multiplier = 150` (1.5×, 100 = sin cambio).
  - `siege_almacen_daily_reduction = 5` (food units/día restadas del consumo si el upgrade está activo y el owner puede pagar — ver spec 2.B).

### Slots / globals nuevos
- 4 slots nuevos (party slots) — ver arriba.
- 0 globals nuevos.

### Opcodes clave
- `party_slot_eq`, `party_get_slot` (ya en uso).
- `val_mul`, `val_div` para aplicar multiplicadores.
- `call_script, "script_center_get_food_consumption", ":center_no"` (ya en uso).

### Valores numéricos a tunear (placeholders)
- `siege_blockade_multiplier`: 1.3–1.5 (Brytenwalda no documenta, recomendación empezar en 1.3).
- `siege_almacen_daily_reduction`: 5–10 (food units/día). Si Almacén da +200 food al store de un castle, equivale a ~4 días extra de garrison mínima (50/día).
- `siege_base_consumption`: NO cambiar (ya testeado).

### Dependencias
- **Spec 2 (upgrades nuevos)** define los slots que este spec consulta → Spec 1 debe ser compatible con "slot = 0" cuando el upgrade no existe.
- **Spec 3 (cascade de starvation)** se apoya en el valor de `:town_food_store` que ya retorna este spec.

### Riesgos
1. El cálculo actual de `center_get_food_consumption` está condicionado a `$g_dplmc_gold_changes >= DPLMC_GOLD_CHANGES_MEDIUM` (líneas 39-72). **Las nuevas fórmulas deben respetar la misma guarda** para mantener compatibilidad con jugadores en modo "low changes".
2. La comida de towns (50,000 food_store_limit) es enorme comparada con la de castle (1,500). Cambiar consumo sin ajustar limit puede hacer que un castle muera de hambre antes de que se note.
3. `slot_center_blockaded` no existe en Dickplomacy (lo usa Brytenwalda). Si lo agregamos, hay que decidir si el sistema de circunvalación se porta de Brytenwalda o si solo se usa como flag de control (e.g. el spec 3.1 artillería lo setea).

### Complejidad
**MEDIUM** — el código del consumo es fácil, pero hay decisiones de diseño (¿el bloqueo multiplica o suma? ¿el Almacén reduce consumo diario o aumenta el store inicial?) que tocan la fórmula entera. Recomiendo **2 commits**: 1) extraer constantes + agregar slots vacíos + agregar hook de bloqueo (placeholder sin efecto), 2) wire-up de Almacén cuando exista el upgrade.

---

## Spec 2 — Center upgrades: Armería / Almacén / Defensas (sección 2.2)

### Objetivo
Tres nuevos upgrades para centros amurallados. Usan el sistema de upgrades existente (`slot_center_current_improvement`, `slot_center_improvement_end_hour`, `script_get_improvement_details`, `script_improve_center`).

### Estado actual
`source\module_constants.py:491-502` define los slots de upgrades existentes:
- `slot_center_has_manor` (130) – village only
- `slot_center_has_fish_pond` (131) – village
- `slot_center_has_watch_tower` (132) – village
- `slot_center_has_school` (133) – village
- `slot_center_has_messenger_post` (134) – town/castle/village
- `slot_center_has_prisoner_tower` (135) – town/castle

`walled_center_improvements_begin = 134`, `walled_center_improvements_end = 136`.

`source\scripts\center_upgrades.py` corre cada 12h y setea el slot del upgrade a 1 cuando termina el tiempo de construcción.

`source\scripts\get_improvement_details.py:16-50` retorna el nombre, descripción y costo (reg0) por upgrade.

### Archivos a crear / modificar
- **Modificar** `source\module_constants.py` — agregar al final del bloque (ver save-compat):
  - `slot_center_has_armeria = 216` (al alcance de walled centers, junto a `prisoner_tower`).
  - `slot_center_has_almacen_provisiones = 217`.
  - `slot_center_has_defensas = 218`.
  - Actualizar `walled_center_improvements_end = 219` (¡cuidado: cambiar este rango rompe saves que tienen `current_improvement` con índice antiguo! Mejor NO expandir el rango, usar los slots directos por nombre como hacen `get_improvement_details`).
  - Constantes de costo y duración:
    - `siege_armeria_cost = 12000`, `siege_armeria_build_days = 10`.
    - `siege_almacen_cost = 8000`, `siege_almacen_build_days = 7`.
    - `siege_defensas_cost = 15000`, `siege_defensas_build_days = 12`.
- **Modificar** `source\scripts\get_improvement_details.py` — agregar tres ramas `try_begin`:
  - `slot_center_has_armeria` → "Armería", "Triples las municiones del defensor...", reg0 = 12000.
  - `slot_center_has_almacen_provisiones` → "Almacén de Provisiones", "...", reg0 = 8000.
  - `slot_center_has_defensas` → "Defensas Reforzadas", "+X% al daño defensor en la muralla...", reg0 = 15000.
- **Modificar** `source\game_menus\mnu_center_improve.py` (existe, no leído — verificar) — agregar las tres opciones al menú de "Build improvement" con condiciones:
  - `slot_center_current_improvement == 0` (no hay construcción en curso).
  - El slot destino está libre (= 0).
  - El owner puede pagar el costo (en towns/castles que ya son del player).
- **Modificar** `source\scripts\center_upgrades.py` — sin cambios necesarios, ya que el slot seteado a 1 cuando termina la construcción dispara las mecánicas downstream (ver spec 1).

### Slots / globals nuevos
- 3 slots nuevos (party) — ver arriba.
- 0 globals nuevos (la comida y munición se manejan por slot).

### Opcodes clave
- `party_slot_eq`, `party_get_slot`, `party_set_slot`.
- En `mnu_castle_besiege.py` (spec 5) usarlos para condicionar las opciones del menú de asedio.
- En `script_center_get_food_consumption.py` (spec 1) para reducir consumo si Almacén está activo.

### Valores numéricos a tunear
| Upgrade | Costo (denars) | Días build | Efecto |
|---|---|---|---|
| Armería | 12,000 | 10 | 3× projectiles defender |
| Almacén | 8,000 | 7 | +200/+300 food store al iniciar siege |
| Defensas | 15,000 | 12 | +20% damage al defender en wall mission |

### Decisión: comportamiento de consumo (ver spec 4 decisión 3)
- **Armería:** single-use per siege battle. Reset a 0 después de batalla. Trigger ideal: `mnu_castle_taken.py:48` y `game_event_simulate_battle.py:573` (donde se llama `script_lift_siege`).
- **Almacén:** permanent, conditional. Active mientras owner pueda pagar weekly maintenance (placeholder: 50 denars/semana). Si no paga, slot se queda en 1 pero el efecto se pausa.
- **Defensas:** permanent, always-active. Slot = 1 → +X% defender damage.

### Dependencias
- **Spec 1** lee `slot_center_has_almacen_provisiones` para reducir consumo diario.
- **Spec 9 (catapulta atacante)** es el par atacante de la Armería.
- **Spec 6 (artillería)** es el par atacante de las Defensas.

### Riesgos
1. **Save compat crítica:** los 3 slots nuevos deben ser valores nuevos, no reusar los existentes (130-135).
2. **No se debe permitir construir los 3 upgrades en villages** (solo en towns/castles). Verificar guard de `mnu_center_improve.py` con `is_between, ":center_no", walled_centers_begin, walled_centers_end`.
3. El "consume on use" de Armería requiere un punto de reset. Si se resetea en `script_lift_siege`, hay que tener cuidado con el caso donde la siege se cancela sin batalla (e.g. el jugador levanta el asedio manualmente o gana la fortaleza de otra forma).
4. **Tres nuevos upgrades inflarán el menú de mejoras.** Considerar agrupar bajo "Defensive Improvements" (sub-menú) para no romper el flujo actual.

### Complejidad
**MEDIUM** — la mecánica de construction ya existe, agregar 3 opciones al menú es SIMPLE. La parte difícil es el comportamiento especial de cada upgrade (consume-on-use, weekly-maintenance, damage-modifier en mission template). Recomiendo **3 commits**: uno por upgrade, en este orden: Defensas (más simple) → Almacén → Armería.

---

## Spec 3 — Cascade de starvation del garrison (sección 2.3)

### Objetivo
Cuando `:town_food_store <= 0`:
- **Día 0 (food = 0):** 10% de wound a garrison (ya existe, no cambiar el % por ahora).
- **Día +24h después del primer batch:** reloj de rendición. Si no llega comida/relief en 24h, garrison entero se rinde (todo wounded, el centro cambia de owner al attacker si lo es, o se neutraliza si no).

### Estado actual
`source\scripts\process_sieges.py:104-108` ya implementa el día 0:
```python
(le, ":town_food_store", 0), #town is starving
(store_random_in_range, ":r", 0, 100),
(lt, ":r", 10),
(call_script, "script_party_wound_all_members", ":center_no"),
```

**Falta:** el reloj de 24h, la rendición, y el mensaje.

### Archivos a crear / modificar
- **Modificar** `source\scripts\process_sieges.py`:
  - En la rama `(le, ":town_food_store", 0)`, agregar:
    1. Set `slot_center_siege_starvation_start_hour` cuando food llega a 0 por primera vez.
    2. Comparar `(cur_hours - starvation_start) >= 24` → surrender: `script_party_wound_all_members` + `script_lift_siege` (que limpia `slot_center_is_besieged_by`).
    3. Mensaje al player si el centro es relevante (`:center_no == $g_player_besiege_town` o `slot_town_lord == trp_player`).
  - El `:center_no` en town debe también ser transferido al attacker si el attacker es el player. Si es AI, usar el path existente de `script_give_center_to_faction` que ya es llamado por `game_event_simulate_battle.py:584`.
- **Modificar** `source\module_constants.py`:
  - `slot_center_siege_starvation_start_hour = 219` (placeholder, slot nuevo).
  - `siege_surrender_clock_hours = 24` (constante).
  - `siege_surrender_wound_percent = 100` (placeholder, empezar en 100% = todo wounded).
- **Modificar** `source\ids\ID_strings.py` — agregar string:
  - `str_siege_garrison_surrendered = "The garrison of {s1}, starved and broken, surrenders to the besieger."` (texto a redactar, agregar al final de la lista de strings para save-compat).
- **Modificar** `source\simple_triggers\process_sieges.py` (registro en `module_simple_triggers.py`) — verificar que el interval es 24h o menos. Si es >24h, hay que dividir la frecuencia. **Confirmar investigando** el interval real.

### Slots / globals nuevos
- 1 slot nuevo (`slot_center_siege_starvation_start_hour`).
- 0 globals nuevos.
- 1 string nuevo.

### Opcodes clave
- `store_current_hours`, `val_sub`, `ge` (comparar tiempo).
- `call_script, "script_party_wound_all_members", ":center_no"`.
- `call_script, "script_lift_siege", ":center_no", 0`.
- `call_script, "script_give_center_to_faction", ":center_no", ":winner_faction"`.
- `display_log_message, "str_siege_garrison_surrendered", 0` (mensaje al log, no display_message).

### Valores numéricos a tunear
- `siege_surrender_clock_hours = 24` (spec dice 24h, es lo pedido).
- `siege_surrender_wound_percent = 100` (puede empezar en 100% wound = garrison muerto, pero el centro queda transferido igual).
- Wound % al inicio: mantener 10% (spec dice "maybe tied to garrison strength" — lo dejamos en 10% para la primera iteración).

### Dependencias
- **Spec 1** mantiene la fórmula de consumo.
- **Spec 9 (script_game_event_simulate_battle)** consume el resultado de la rendición si el relief llega en el medio. Verificar que el lift_siege en surrender se ejecuta ANTES de la batalla de relief, o el flujo entra en un loop.

### Riesgos
1. **Loop infinito con relief:** si el relief llega a la hora 23:59, el script no ha rendido el garrison todavía. Después el relief gana la batalla y `script_lift_siege` se llama desde `game_event_simulate_battle.py:573`. OK.
2. **Si el player es el garrison owner y está ausente:** el mensaje debe seguir apareciendo en el log cuando vuelve, o el spec del 24h es muy corto para un mensaje de aviso. **Sugerencia:** si food llega a 0, mostrar un mensaje inmediato al owner del centro (player) y guardar el start hour. El mensaje de los 24h se muestra solo si el owner está en el mapa.
3. **Casos de AI que no son el attacker:** si el attacker es un lord AI y el owner del centro es un lord AI, el surrender debe transferir el centro al attacker. Eso ya existe en `script_lift_siege` con `script_give_center_to_faction`, pero hay que llamarlo explícitamente.
4. **Conquista sin batalla:** en el flujo actual, `script_lift_siege` solo limpia el flag `slot_center_is_besieged_by` y resetea `$g_siege_method` si el centro es `$g_player_besiege_town`. **NO** transfiere el centro. Hay que hacer la transferencia explícita en este spec.

### Complejidad
**MEDIUM** — la mecánica de los 24h es SIMPLE, pero la integración con la AI (transferir el centro, mensaje al owner ausente) requiere varios paths. Recomiendo **2 commits**: 1) clock de 24h con wound al garrison, sin transferencia de centro, 2) transferencia de centro al attacker y mensaje.

---

## Spec 4 — Starve-out del player (sección 2.4)

### Objetivo
Cuando el player es el besieger y la comida de `p_main_party` llega a 0:
- **Día 0:** troops del player wounded (un batch).
- **Día +24h:** el asedio se cancela automáticamente, con mensaje. Slots reseteados, el player puede re-engagear después de resupply.

### Estado actual
`source\simple_triggers\consume_food.py:22-97` corre cada 14h, consume comida del inventario del player, y muestra "Party has nothing to eat!" si no hay. **No cancela el asedio.**

`source\scripts\lift_siege.py:26-43` limpia `slot_center_is_besieged_by` y `$g_siege_method`. No toca `$g_player_besiege_town` directamente, pero es la forma estándar de cancelar un asedio.

### Archivos a crear / modificar
- **Crear** `source\simple_triggers\player_siege_starvation.py` (NUEVO):
  - Interval 14h (o 24h, TBD; alinear con `consume_food.py` para que ambos estén en el mismo ciclo).
  - Condición: `$g_player_besiege_town > 0` (player está sitiando).
  - Calcular food del player:
    - `call_script, "script_consume_food", 0` → no, ese consume. Necesitamos solo verificar.
    - Solución: reusar lógica de `consume_food.py:39-49` que cuenta `number_of_foods_player_has`.
  - Si food == 0:
    - Si `$g_player_siege_starvation_start_hour == 0`, setear a `cur_hours`.
    - Si `cur_hours - $g_player_siege_starvation_start_hour >= 24`:
      - `display_message, "@Your troops are too hungry to fight! The siege of {s1} has been lifted."`
      - `call_script, "script_lift_siege", "$g_player_besiege_town", 0`.
      - `assign, "$g_player_besiege_town", -1`.
      - `assign, "$g_siege_method", 0`.
      - `assign, "$g_siege_force_wait", 0`.
      - `assign, "$g_player_siege_starvation_start_hour", 0` (reset).
    - Else (entre hora 0 y 24): no hacer nada, dejar correr el reloj. Mostrar un mensaje si el player está en el menu `mnu_castle_besiege`? (opcional, dejar para iteración 2).
  - Si food > 0: `assign, "$g_player_siege_starvation_start_hour", 0` (reset del reloj, ya no está starving).
- **Modificar** `source\module_constants.py`:
  - **Agregar al final de `variables.txt`** (no en constants.py, es un global):
    - `g_player_siege_starvation_start_hour` (al final, después de `g_siege_method_finish_hours`).
- **Modificar** `source\simple_triggers\module_simple_triggers.py` (o el archivo que agrega todos los triggers):
  - Agregar el nuevo trigger `player_siege_starvation_simple_triggers` a la lista.
- **Modificar** `source\scripts\lift_siege.py`:
  - Agregar al final: `assign, "$g_player_siege_starvation_start_hour", 0` para que un lift manual (por el player dando "abandon siege") también resetee el clock.
  - Mismo en `mnu_castle_besiege.py:319-322` (el "lift_siege" menu item) — agregar la línea de reset.

### Slots / globals nuevos
- 1 global nuevo: `g_player_siege_starvation_start_hour`.

### Opcodes clave
- `call_script, "script_consume_food", 0` (cuenta, no consume).
- `store_current_hours`, `val_sub`, `ge`.
- `display_message`.
- `call_script, "script_lift_siege"`.
- `assign, "$g_player_besiege_town", -1`.

### Valores numéricos a tunear
- Starvation clock: 24h (spec dice 24h, fijo).
- Frecuencia del trigger: 14h (alineado con `consume_food.py`) — el clock de 24h se verifica con margen.
- Wound % al día 0: TBD. Spec dice "some troops get wounded". Una opción: copiar el 10% del garrison starvation para simetría. Otra opción: empezar con 20% (más severo para el player). **Recomendación: 15% para diferenciarlo del garrison.**

### Dependencias
- **Spec 3** usa la misma mecánica de starvation-clock. Implementar 3 antes que 4 para validar la lógica del clock.
- **Spec 12 (auto_besiege_progress)** — verificar que el nuevo trigger no interfiera con la lógica de distance check.

### Riesgos
1. **Race condition con `auto_besiege_progress.py:42-43`:** el trigger viejo puede hacer `start_encounter` justo cuando el nuevo trigger quiere `lift_siege`. Solución: el nuevo trigger corre con `eq, "$g_siege_force_wait", 0` para no interferir con un wait del player.
2. **Si el player tiene 1 food item pero el trigger corre 14h después:** el `consume_food.py` ya consumió ese food. El nuevo trigger puede verificar inmediatamente DESPUÉS de `consume_food` (mismo interval) → OK, el clock se resetea cuando hay food.
3. **El mensaje "too hungry" puede spamear si el trigger corre cada 14h y el player está entre 0 y 24h.** Solución: solo mostrar el mensaje al pasar la marca de 24h, no en cada check.
4. **Si el player está en el menú `mnu_castle_besiege` cuando se cumple el clock:** el `display_message` aparece OK. El `lift_siege` puede ejecutarse mientras el menú está abierto. **Confirmar** que esto no rompe la UI (probablemente se necesita `change_screen_return` o un `jump_to_menu`).

### Complejidad
**MEDIUM** — el trigger es SIMPLE, pero la integración con `lift_siege` y el reset de múltiples variables requiere cuidado. Recomiendo **1 commit** después de implementar el spec 3 (comparten mecánica).

---

## Spec 5 — Minimum besieger force (sección 2.5)

### Objetivo
Para iniciar o mantener un asedio, el atacante debe tener **total party power >= garrison power**. Aplica a:
- Player: en `mnu_castle_besiege` (cuando entra al menú, o cuando AI lord entra al menu por `mnu_siege_started_defender`).
- AI lords: en `script_npc_decision_checklist_evaluate_enemy_center_for_attack` y `script_calculate_center_assailability_score` (donde deciden si atacar).

### Estado actual
`source\scripts\calculate_center_assailability_score.py:171-185` ya hace un power_ratio check, pero:
1. Usa `slot_party_cached_strength` (no "total party power").
2. La fórmula es `total / target * 100`, con un threshold de 120% (`ge, ":power_ratio", 120`).
3. **No se chequea en el momento de iniciar el asedio** (solo en la decisión de AI de moverse a atacar). El player puede pasar por alto este check entrando al `mnu_castle_besiege` con 10 soldiers.

`source\game_menus\mnu_castle_besiege.py:17-174` no tiene un guard de power. El player puede sitiar cualquier centro con cualquier fuerza.

### Archivos a crear / modificar
- **Modificar** `source\game_menus\mnu_castle_besiege.py` — agregar en el bloque de condiciones del menu (header `conditions`, no `consequences`):
  - Calcular: `call_script, "script_party_calculate_strength", "p_main_party", 0` → `reg0` = fuerza del player.
  - Calcular: `call_script, "script_party_count_fit_for_battle", "$g_encountered_party", 0` → `reg0` = fuerza de la guarnición.
  - Comparar: `lt, ":player_power", ":garrison_power"` → **bloquear** la entrada (no mostrar el menú, mostrar `display_message` y `jump_to_menu, "mnu_castle_outside"` o similar).
  - Mensaje: `"You don't have enough troops to besiege {s1}. You need at least {reg0} more soldiers."` (donde reg0 = garrison_power - player_power).
  - **Excepción:** `eq, "$cheat_mode", 1` permite pasar.
- **Modificar** `source\scripts\calculate_center_assailability_score.py:171-185`:
  - La fórmula ya hace `power_ratio = total * 100 / target`. El threshold es 120. Spec dice ">=" o ">= 80%". **Recomendación:** mantener 120 (consistente con código existente) pero agregar una rama explícita:
    ```python
    (lt, ":power_ratio", 100),  # must be strictly greater
    (assign, ":result", -1),
    (assign, ":explainer_string", "str_center_besieger_force_too_small"),
    ```
    Esto va ANTES del `ge, ":power_ratio", 120` actual, o en lugar de él.
- **Modificar** `source\scripts\npc_decision_checklist_evaluate_enemy_center_for_attack.py`:
  - Línea 272 ya tiene `(ge, ":enemy_strength", ":total_strength")` que rechaza si enemy_strength >= total. Esto es el equivalente AI del spec. **Verificar que el threshold es estricto** (`ge` ya lo es).
  - **Recomendación:** dejarlo como está y solo agregar un test más explícito (en el `try_begin` alrededor de la línea 234).
- **Modificar** `source\ids\ID_strings.py`:
  - `str_center_besieger_force_too_small = "Our forces are too small to lay siege to {s8}."`.
  - `str_player_force_too_small_to_besiege = "You don't have enough troops to besiege {s1}..."`.
- **Modificar** `source\module_constants.py`:
  - `siege_min_besieger_power_ratio = 100` (1:1 = 100%).

### Slots / globals nuevos
- 0 nuevos. Solo constantes.

### Opcodes clave
- `call_script, "script_party_calculate_strength", "p_main_party", 0` — esta retorna la fuerza escalada.
- `call_script, "script_party_count_fit_for_battle", ":center_no", 0` — esta retorna soldados "fit".
- `lt`, `ge` para comparar.

### Valores numéricos a tunear
- **Decision (spec pregunta):** strict `>= 100%` o lenient `>= 80%`? **Recomendación:** `>= 100%` (strict, no roleplay exception). Brytenwalda no tiene esto documentado.
- Si `>= 100%`, el caso "20 soldiers besieging 200 garrison" queda bloqueado. Caso 100 vs 100 pasa.
- Excepción: cheat mode.

### Dependencias
- **Spec 12 (auto_besiege_progress)** — el trigger viejo llama `start_encounter` cuando el método está listo. **Verificar** que la falta de tropas no bypasee el menu `mnu_castle_besiege` (no debería, el start_encounter se hace después del menu).

### Riesgos
1. **Power caching:** `script_party_calculate_strength` itera tropas. Llamarlo en un menu condition se ejecuta cada vez que el menu se renderiza. Para el player es OK (party size < 200). Para un centro grande (200 troops) puede ser caro. Si hay lag, cachear en slot o usar `slot_party_cached_strength` (que ya existe y se actualiza en `cache_party_strengths.py`).
2. **AI lord behaviour:** el spec dice "AI faction strategy in `decide_faction_ais.py` / `process_vassal_ai.py`". Pero esas son **wrappers** que llaman a `script_npc_decision_checklist_evaluate_enemy_center_for_attack` y `script_calculate_center_assailability_score`. El check real está en los scripts profundos, no en los wrappers. **No tocar los wrappers** — tocar los scripts profundos.
3. **Breakpoint del 100% es estricto en la práctica:** un AI con 99 soldados y un garrison de 100 NO podrá atacar. Esto cambia la dinámica de la AI. **Test extensivo** con diferentes tamaños de facción.
4. **El player puede evitar el check usando el cheat menu** (`$cheat_mode == 1`). OK por diseño.

### Complejidad
**MEDIUM** — el check en sí es SIMPLE, pero el balance del threshold es la parte difícil. Recomiendo **2 commits**: 1) el check en el menu con un threshold placeholder (200%) y message, 2) el check en AI scripts y el threshold final tuneado.

---

## Spec 6 — Artillería (sección 3.1)

### Objetivo
Upgrade del atacante durante el asedio: triples arrows/bolts, 1.5× throwables/gunpowder. Aplica a las municiones del player durante el wall assault. Consume tiempo.

### Estado actual
No existe un sistema de "ranged prep" para el atacante. Las municiones son las que el player carga en su inventario (`script_consume_food` no toca municiones, son consumo por battle).

### Archivos a crear / modificar
- **Crear** `source\game_menus\mnu_build_artillery.py` (NUEVO, paralelo a `mnu_construct_ladders.py`):
  - Muestra el tiempo requerido (basado en engineer skill + número de hombres).
  - Opción "Do it." → setea `$g_siege_method = 3` (nuevo, junto a 1=ladders, 2=tower) y `rest_for_hours_interactive`.
  - Opción "Go back" → vuelve a `mnu_castle_besiege`.
- **Modificar** `source\game_menus\mnu_castle_besiege.py:288-292`:
  - Agregar opción:
    ```python
    ("build_artillery", [(eq, "$g_siege_method", 0), (party_slot_eq, "$g_encountered_party", slot_center_armeria_active, 0)], # no se puede construir artillería si la armería del defensor está activa (spec 2.A dice que triplica projectiles)
     "Set up siege artillery (doubles your ranged ammo).", [(jump_to_menu, "mnu_build_artillery")]),
    ```
  - En la sección de status (líneas 60-90), agregar string para `g_siege_method = 3`.
- **Modificar** `source\simple_triggers\auto_besiege_progress.py`:
  - Agregar la rama `(eq, "$g_siege_method", 3)` para que el auto-start funcione.
- **Modificar** `source\module_constants.py`:
  - `g_siege_method_artillery = 3` (constante simbólica).
  - `siege_artillery_bonus_arrow_multiplier = 300` (3× en %).
  - `siege_artillery_bonus_throwable_multiplier = 150` (1.5× en %).
  - `siege_artillery_build_hours_per_man = 2` (TBD: horas-hombre / 100).
- **Modificar** `source\module_mission_templates.py` (mission template `mt_castle_attack_walls_ladder` y `mt_castle_attack_walls_belfry`):
  - En el `ti_on_init` o `ti_before_mission_start`, si la artillería está activa, multiplicar las municiones del attacker.
  - **Implementación detallada:** el sistema de municiones se controla por item. La artillería es un **multiplicador** sobre el inventory. **Detalle: el spec dice "triples available arrows/bolts" — esto es un boost, no un add.** La forma más limpia es: en `mt_castle_attack_walls_*`, leer un slot y aplicar un `multiplayer_item` o agregar items duplicados. **Verificar con el opcode de misión que esto es factible** (puede que requiera modificar el setup de la batalla, que está en `mnu_castle_besiege.py:228-278`).
- **Modificar** `source\scripts\game_event_simulate_battle.py` (si la artillería también aplica en auto-resolve):
  - Opcional. Spec dice "during the wall assault mission", que es misión manual. Si el player hace "Order your soldiers to attack while you stay back" (`mnu_castle_attack_walls_simulate.py`), la artillería también aplica. **Investigar** cómo se procesa esa simulación.

### Slots / globals nuevos
- 0 slots nuevos. El `$g_siege_method = 3` ya cubre el estado.
- 1 método nuevo en `$g_siege_method` (que ya existe como global).

### Opcodes clave
- (mission template) `multiplayer_item` o similar para boost de items.
- `val_mul` para multiplicar en mission init.
- Opcodes de inventory en mission: investigar `add_ammo_to_wielded_weapon`, `player_has_item` chains.

### Valores numéricos a tunear
- Multipliers: 3× arrows/bolts, 1.5× throwables/gunpowder (placeholder spec, ajustar playtest).
- Tiempo de build: proporcional a men count + engineer skill. Fórmula sugerida:
  ```
  hours = base_hours * (100 - engineer_skill * 3) / 100
  base_hours = 48 (2 días)
  men_required = 50 (Brytenwalda-style)
  ```
- Pairing con Armería: si el defender tiene Armería activa, el bonus del attacker se REDUCE a la mitad (counter play). Confirmar design.

### Dependencias
- **Spec 2.A (Armería)** es el counter del defender.
- **Spec 9 (catapulta atacante)** es la versión "más pesada" — ¿son la misma cosa o separadas? Spec 9 sugiere que son separadas (catapulta da +X% damage, artillería da +ammo). Recomendación: implementar Artillería primero como spec 6, y Catapulta (spec 9) después si se ve necesario.

### Riesgos
1. **Los mission templates están en `module_mission_templates.py` y son código crítico.** Modificarlos sin test extensivo rompe el combate. **Plan: hacer un backup explícito antes de tocar.**
2. **El spec dice "before or after building ladders/siege tower".** Eso significa que artillería NO compite con ladders/tower, sino que se puede construir en paralelo. Pero `$g_siege_method` solo guarda 1 valor. **Recomendación:** usar el slot existente `slot_center_siege_with_belfry` o un slot nuevo para "artillería activa" independiente de `g_siege_method`.
3. **Si el player construye artillería y luego abandona el asedio:** la artillería se "pierde" (es single-use per siege, como la Armería). **Decisión:** ¿se resetea al levantar el asedio? Spec no lo dice, pero consistente con la analogía de Armería: sí.
4. **Municiones de las ballistas (que usan bolts/rocks en muros):** ¿también se multiplican? El spec no menciona ballistas. Asumir que sí, son "projectiles".

### Complejidad
**COMPLEX** — la integración con mission templates es la parte difícil. El trigger/menu es SIMPLE. Recomiendo **3 commits**: 1) menu + global flag, 2) multiplier en mission template, 3) reset al levantar asedio.

---

## Spec 7 — Sanidad / Camp sanitation (sección 3.2)

### Objetivo
Sin sanidad: el asedio solo puede durar 2 días, luego 1/3 de los troops heridos por día.
Con sanidad: el attrition se mitiga o elimina. Requiere X hombres y Y horas para construir.

### Estado actual
No existe. La spec es de 0 a 1. La lógica más cercana es el `slot_center_siege_hardness` que ya existe (línea 397 de module_constants), pero su uso es diferente (lo usa el defender para el retreat check en `mnu_siege_started_defender.py:106-108`).

### Archivos a crear / modificar
- **Modificar** `source\module_constants.py`:
  - `g_siege_sanitation_built = 0` (placeholder, ¿global o slot?). **Recomendación: slot party del centro** (`slot_center_siege_sanitation` = 220).
  - Constantes:
    - `siege_sanitation_men_required = 50` (Brytenwalda: 50).
    - `siege_sanitation_build_hours = 24` (1 día).
    - `siege_sanitation_max_days_no_sanitation = 2` (límite antes de attrition).
    - `siege_sanitation_attrition_percent = 33` (1/3 herido por día).
- **Crear** `source\game_menus\mnu_build_sanitation.py` (NUEVO):
  - Muestra hombres disponibles vs requeridos, tiempo de build.
  - Opción "Build latrines" → `party_set_slot, "$g_encountered_party", slot_center_siege_sanitation, 1`, setea un `slot_center_siege_sanitation_build_hour` (¿necesario? Si es 24h y se construye "in place", no necesita timer).
  - **Decisión:** ¿la sanidad toma 24h con un rest_for_hours_interactive, o se construye instantáneamente como flag? Spec dice "requires X hours of work", así que necesita timer. **Recomendación:** usar `slot_center_siege_sanitation_end_hour` y un check en `center_upgrades.py`.
- **Modificar** `source\game_menus\mnu_castle_besiege.py:288-292`:
  - Agregar opción:
    ```python
    ("build_sanitation", [(eq, "$g_player_siege_sanitation", 0), ...], "Build latrines and wells at the camp.", [(jump_to_menu, "mnu_build_sanitation")]),
    ```
- **Modificar** `source\scripts\process_sieges.py`:
  - En la rama de `slot_center_is_besieged_by > 0` (línea 33+), agregar:
    1. `party_get_slot, ":sanitation_end_hour", ":center_no", slot_center_siege_sanitation_end_hour`.
    2. Si `ge, ":cur_hours", ":sanitation_end_hour"`: setear `slot_center_siege_sanitation = 1`.
    3. Si `slot_center_siege_sanitation != 1` y `party_get_slot, ":siege_start", ":center_no", slot_center_siege_begin_hours`:
       - `val_sub, ":cur_hours", ":siege_start"` → días de asedio.
       - Si `gt, ":days", 2`: cada día (chequear con mod 24h), `call_script, "script_party_wound_all_members", ":besieger_party"`.
- **Modificar** `source\module_mission_templates.py` (mission templates de siege assault):
  - En el ti_on_init, si la sanidad NO está construida, agregar un modifier de "diseased" a los troops del attacker. **Esto es invasivo.** Alternativa: aplicar la attrition solo DESPUÉS de cada battle, no durante. Spec es ambigua. **Recomendación: aplicar la attrition via process_sieges (post-battle), no en mission init.**
- **Modificar** `source\ids\ID_strings.py`:
  - `str_siege_camp_disease_warning = "Your camp is rife with disease. Men are falling ill."`.

### Slots / globals nuevos
- 2-3 slots nuevos:
  - `slot_center_siege_sanitation` (0/1).
  - `slot_center_siege_sanitation_end_hour` (timestamp).
  - Opcional: `slot_center_siege_sanitation_bonus_percent` si se quiere diferentes niveles.
- 0 globals nuevos.

### Opcodes clave
- `party_set_slot`, `party_get_slot`.
- `call_script, "script_party_wound_all_members"`.
- `rest_for_hours_interactive`.

### Valores numéricos a tunear
- `siege_sanitation_men_required = 50` (placeholder).
- `siege_sanitation_build_hours = 24` (placeholder, 1 día).
- `siege_sanitation_max_days_no_sanitation = 2` (spec dice 2).
- `siege_sanitation_attrition_percent = 33` (spec dice 1/3 = 33%).

### Decisiones de diseño
- **¿La sanidad se mantiene entre asedios?** Spec no lo dice. **Recomendación:** sí, el slot es per-center. Si el player asedia el mismo castle de nuevo, la sanidad ya está hecha. Eso es consistente con "build once, persistent".
- **¿Y si el player cambia de asediado?** Slot se queda en el centro anterior, pero como cada centro tiene su propio slot, no afecta.
- **¿La attrition es "1/3 wounded per day" o "1/3 chance per troop per day"?** Spec dice "wounds 1/3 of the besieger's troops". Interpretación: cada día, 1/3 del total es wounded. **Recomendación: 33% chance PER troop, similar al garrison starvation.**

### Dependencias
- **Spec 1** corre cada 24h (mismo trigger).
- **Spec 4 (player starvation)** ya tiene clock de 24h. Es buena idea implementar sanidad en el mismo commit para validar la interacción.

### Riesgos
1. **El "1/3 wounded per day" es BRUTAL.** Con 2 días de límite, el player tiene 0-2 días para asediar sin construir sanidad. **Esto cambia la dinámica entera de los asedios largos.** Es el efecto deseado, pero requiere playtest extensivo.
2. **Edge case:** si el player está asediando un castle chico y termina el asedio en 24h, la attrition nunca se activa. OK, no problem.
3. **Edge case:** si el player construye sanidad en día 1 y luego se queda 5 días más, la attrition está mitigada. ¿"mitigada" significa 0% o 10% (reducida)? Spec dice "mitigated or removed". **Recomendación: 0% (removed)** para la primera iteración. Fácil de balancear a "mitigated" después.
4. **¿La sanidad consume recursos del player (denars/comida)?** Spec no lo dice. **Recomendación: no consume.** Es solo tiempo + hombres.

### Complejidad
**MEDIUM** — la lógica del timer + trigger es SIMPLE, pero el balance (2 días / 33%) es agresivo. Recomiendo **2 commits**: 1) timer + flag (sin effect), 2) el attrition en process_sieges.

---

## Spec 8 — Foraging quest template (sección 3.3)

### Objetivo
El player puede emitir un quest `qst_bring_food_to_siege` desde el menú de asedio. Un NPC/companion/vassal/marshal lleva la comida al campo. Al llegar, la comida se suma al inventario del player (o a un "siege supply pool" separado).

### Estado actual
Ya existe un quest similar para AI lords: `qst_deliver_cattle_to_army` (ver `source\simple_triggers\deliver_cattle.py:38-58` y `source\scripts\get_quest.py` para su setup). **Reusar la mecánica**, solo cambiar el target.

### Archivos a crear / modificar
- **Modificar** `source\module_constants.py`:
  - Agregar al final de los quests:
    - `qst_bring_food_to_siege = "qst_bring_food_to_siege"` (ID simbólico, valor numérico a asignar en `ID_quests.py`).
  - Constantes:
    - `siege_foraging_min_amount = 10` (food units mínimas para emitir el quest).
    - `siege_foraging_amount_per_man = 2` (food units requeridos por hombre del asedio).
- **Modificar** `source\ids\ID_quests.py`:
  - Agregar al final de la lista (save-compat): `qst_bring_food_to_siege = N` (asignar el siguiente ID libre).
- **Modificar** `source\scripts\get_quest.py`:
  - No es necesario modificar el dispatcher principal (`get_quest` da quests a lords en conversación). Este quest se emite desde el menú de asedio, no desde una conversación.
- **Crear** `source\scripts\setup_siege_foraging_quest.py` (NUEVO):
  - Input: `arg1 = giver_troop` (jugador), `arg2 = target_center` (el asediado), `arg3 = amount` (food units).
  - Output: reg0 = quest_id, slots seteados.
  - Llamar `setup_quest_text, "qst_bring_food_to_siege"` con la descripción.
  - Setear slots:
    - `slot_quest_giver_troop = "trp_player"`.
    - `slot_quest_target_center = target_center`.
    - `slot_quest_target_amount = amount`.
    - `slot_quest_current_state = 0`.
    - `slot_quest_expiration_days = 14` (TBD).
    - `slot_quest_gold_reward = 100` (TBD).
  - `call_script, "script_start_quest", "qst_bring_food_to_siege", "trp_player"`.
- **Crear** `source\simple_triggers\siege_foraging_quest_check.py` (NUEVO):
  - Interval 6h (TBD).
  - Si `check_quest_active, "qst_bring_food_to_siege"`:
    - `quest_get_slot, ":target_center", "qst_bring_food_to_siege", slot_quest_target_center`.
    - `quest_get_slot, ":target_amount", "qst_bring_food_to_siege", slot_quest_target_amount`.
    - `quest_get_slot, ":current_state", "qst_bring_food_to_siege", slot_quest_current_state`.
    - Si `p_main_party` está cerca de `:target_center` (distance < 5):
      - Sumar `:target_amount` al `slot_party_food_store` de `:target_center` (que es el food store del player, NO del centro asediado — ver decisiones).
      - `quest_set_slot, "qst_bring_food_to_siege", slot_quest_current_state, ":target_amount"`.
      - `call_script, "script_succeed_quest", "qst_bring_food_to_siege"`.
      - `display_message, "@The food has arrived at your siege camp."`.
- **Modificar** `source\game_menus\mnu_castle_besiege.py`:
  - Agregar opción "Send for food (foraging)" que llame al script `setup_siege_foraging_quest`.
- **Modificar** `source\scripts\abort_quest.py`:
  - Agregar el quest en el switch.

### Decisión: ¿el food se suma al inventario del player o a un pool separado?
Spec pregunta: "Should this food be additive to the player's inventory, or kept separate as a 'siege supply pool'?"
- **Opción A (aditivo al player inventory):** más simple, reusa la mecánica existente de `consume_food.py`.
- **Opción B (siege supply pool separado):** más complejo, requiere un slot/var nuevo.
**Recomendación:** Opción A para v1. El food se suma al inventario del player, que es lo que `consume_food.py` ya consume.

### Decisión: ¿quién lleva la comida?
- Spec menciona: "an NPC (or a vassal, or the marshal)".
- **Recomendación:** el quest es auto-suficiente, no requiere un NPC. El "fetch" lo hace el sistema cuando detecta que el player está cerca del centro asediado (después de N días = expiration). **Esto simplifica enormemente la implementación.**

### Dependencias
- **Spec 7 (sanidad)** se complementa con este (mismo "long siege" decision tree).
- **Spec 4 (player starvation)** es el counter: el foraging quest existe para evitar el starve-out del spec 4.

### Riesgos
1. **Quest template nuevo requiere ID en `ID_quests.py`:** agregar al final de la lista, NO insertar en el medio (save-compat).
2. **El "fetch" automático (sin NPC) puede sentirse como cheating.** El player pide comida y aparece. **Alternativa:** el quest tiene un timer, y la comida aparece en el inventario del player al expirar el timer (no al llegar al centro). **Esto es más simple y honesto.** El "fetch" es el paso de tiempo.
3. **¿El quest es repetible?** Spec no lo dice. **Recomendación: sí, pero con cooldown** (`slot_quest_dont_give_again_remaining_days = 5`).
4. **El "near target_center" check:** el player no está en el centro (está en su siege camp cerca). El distance check necesita ser generoso (distance < 10 al menos).

### Complejidad
**MEDIUM** — la mecánica de quest existe, hay que reusar el patrón. Recomiendo **2 commits**: 1) el quest template (slots, ID, setup script), 2) el menu option + el trigger que lo completa.

---

## Spec 9 — Catapulta atacante (sección 5.1)

### Objetivo
Upgrade de asedio paralelo a la Armería del defensor. El atacante construye catapultas que dan +X% al daño ranged del attacker durante el wall assault. Single-use per siege battle. Tiempo de build: 3 días.

### Estado actual
No existe. **Es el par atacante de la Armería del spec 2.A.** Spec 6 (Artillería) tiene un efecto similar (3× ammo) pero es independiente. **Decisión: ¿son lo mismo o son dos cosas diferentes?**

### Decisión: ¿Catapulta = Artillería o son separadas?
Spec 6 dice: "triples the available arrows / bolts / throwable ammo / gunpowder" — ammo multiplier.
Spec 9 dice: "+X% to attacker archer / ranged damage during the wall assault mission" — damage multiplier.

**Recomendación:** son dos upgrades separados pero complementarios. Catapulta (spec 9) sube el daño, Artillería (spec 6) sube la munición. El player puede construir uno, los dos, o ninguno.

### Archivos a crear / modificar
- **Modificar** `source\module_constants.py`:
  - `g_siege_method_catapult = 4` (junto a 1=ladders, 2=tower, 3=artillery).
  - `siege_catapult_build_hours = 72` (3 días).
  - `siege_catapult_damage_percent = 130` (1.3×, 30% bonus).
  - `siege_catapult_men_required = 100` (TBD, más hombres que ladders).
- **Crear** `source\game_menus\mnu_construct_catapult.py` (NUEVO):
  - Mismo patrón que `mnu_construct_ladders.py` y `mnu_construct_siege_tower.py`.
  - Tiempo: 3 días (vs 1-2 días para ladders).
  - Engineer skill-based formula.
- **Modificar** `source\game_menus\mnu_castle_besiege.py:288-292`:
  - Agregar opción:
    ```python
    ("build_catapult", [(eq, "$g_siege_method", 0)], "Build a catapult (3 days).", [(jump_to_menu, "mnu_construct_catapult")]),
    ```
- **Modificar** `source\simple_triggers\auto_besiege_progress.py`:
  - Agregar la rama `(eq, "$g_siege_method", 4)` para auto-start.
- **Modificar** `source\scripts\game_event_simulate_battle.py`:
  - Si el battle es un siege assault y `:root_attacker_party == "$g_player_besiege_town"` (player como attacker), aplicar `siege_catapult_damage_percent` al `set_battle_advantage` o `set_party_battle_mode`.
  - **Detalle:** la catapulta es per-battle, no per-siege. Se consume después de la batalla. Implementar en `mnu_castle_besiege.py:228-278` (lead_attack) y resetear en `mnu_castle_taken.py:48` (lift_siege).
- **Modificar** `source\module_mission_templates.py` (mission template `mt_castle_attack_walls_ladder` y `mt_castle_attack_walls_belfry`):
  - En el `ti_on_init` o `ti_before_mission_start`, si catapulta está activa, ajustar el `battle_advantage` o agregar un item bonus al player.
  - **Más simple:** aplicar el modifier solo en `game_event_simulate_battle` (auto-resolve) y en el `set_party_battle_mode` del menu de lead attack. El player que entra a la mission tiene la ventaja de la catapulta implícita.
- **Modificar** `source\ids\ID_strings.py`:
  - `str_siege_catapult_ready = "Your catapult is ready. Attacker archers gain +X% damage."` (placeholder).

### Slots / globals nuevos
- 0 slots nuevos. `$g_siege_method` ya cubre el estado.

### Opcodes clave
- `set_battle_advantage` (ya en uso en `mnu_castle_besiege.py:250`).
- `set_party_battle_mode` (ya en uso).
- En mission template: `(set_battle_advantage, ":advantage")` en ti_on_init o similar.

### Valores numéricos a tunear
- `siege_catapult_build_hours = 72` (spec dice 3 días).
- `siege_catapult_damage_percent = 130` (TBD, 1.3× damage o 30% bonus).
- `siege_catapult_men_required = 100` (TBD, mayor que ladders que no requiere).

### Dependencias
- **Spec 6 (Artillería)** se complementa con esta.
- **Spec 2.A (Armería)** es el counter del defender. Si el defender tiene Armería activa, la catapulta del attacker se mitiga. **Implementar la counter-interaction como lógica de mission template: si ambas están activas, damage bonus se anula.**

### Riesgos
1. **"Visual" del spec 9:** spec dice que la catapulta es visual en el scene exterior. Sin assets nuevos, no es factible. **Fallback:** invisible, solo el modifier en el battle result.
2. **Si la catapulta se consume "per battle",** hay que resetear el estado entre battles. Si el player pierde la batalla, ¿la catapulta se consume? **Recomendación: sí, se consume siempre (victoria o derrota).** El effort de construir se "gastó".
3. **La catapulta se puede construir ANTES de ladders/tower (spec dice "optional").** Eso significa que `g_siege_method = 4` (catapulta) NO bloquea construir ladders después. **Implementación:** el menu option aparece con `eq, "$g_siege_method", 0` (igual que ladders/tower). Después de construir la catapulta, `g_siege_method = 4` y las opciones de ladders/tower se ocultan. **Esto bloquea ladders/tower hasta que se consuma la catapulta. No es lo que el spec pide.**

**Corrección al riesgo #3:** spec dice "you can choose to build it or not, then assault". Eso significa: catapulta se construye ADEMÁS de ladders/tower. **Solución:** usar un slot separado (no `g_siege_method`) para catapulta, o permitir que `g_siege_method` acepte valores compuestos (e.g. 5 = ladders + catapulta). **Recomendación:** slot separado:
- `slot_center_siege_catapult_built = 0/1`.
- `slot_center_siege_catapult_consumed = 0/1`.
- Y `g_siege_method` queda en 1 o 2 (ladders o tower).

### Complejidad
**COMPLEX** — la integración con mission template + el reset entre battles es invasiva. Recomiendo **3 commits**: 1) menu + flag (slot nuevo), 2) damage bonus en mission template, 3) reset en lift_siege.

---

## Spec 10 — Trigger de starvation del player (vinculado a 2.4)

### Objetivo
Es el MISMO spec que el spec 4 de starvation del player. Spec 4 cubre la implementación. Spec 10 pide explícitamente que se liste como trigger separado.

**Por lo tanto: este spec está resuelto por el spec 4.** Ver spec 4 para detalles completos.

### Delta
- El trigger debe ser **un nuevo simple trigger** en `source\simple_triggers\player_siege_starvation.py` (no dentro de `consume_food.py` ni dentro de `process_sieges.py`).
- Debe correr independiente de los otros para que se pueda debuggear/aislar.
- Interval 14h (mismo que `consume_food.py`).

### Archivos a crear / modificar
- Idéntico a spec 4. **Ver spec 4.**

### Dependencias
- Spec 4 (es el mismo).

### Complejidad
**MEDIUM** — ver spec 4.

---

## Spec 11 — Investigación del flujo `script_game_event_simulate_battle` (sección 5)

### Objetivo
Entender qué pasa con los slots nuevos (Armería, Almacén, etc.) cuando:
- Un relief force encuentra al besieger en el mapa.
- El atacante gana la batalla del relief.
- El atacante pierde la batalla del relief.

### Estado actual — Análisis estático

`source\scripts\game_event_simulate_battle.py` es el manejador principal de batallas simuladas (relief, villager raids, etc., NO wall assault missions).

**Línea 71-72:** `party_collect_attachments_to_party, ":root_defender_party", "p_collective_ally"` y `":root_attacker_party", "p_collective_enemy"`. Esto reúne las parties del bando.

**Línea 145-163:** Cálculo de casualties via `inflict_casualties_to_party_group`. Esto es la simulación de la batalla.

**Línea 515-700:** Sección "Center captured" — se ejecuta cuando uno de los bandos llega a strength 0.
- **Línea 573:** `call_script, "script_lift_siege", ":root_defeated_party", 0` — si el centro es `:root_defeated_party` (osea, el attacker ganó la batalla contra un centro), se lifta la siege.
- **Línea 584:** `call_script, "script_give_center_to_faction", ":root_defeated_party", ":winner_faction"`.

**Lo que pasa con cada escenario:**

| Escenario | `:root_defender_party` | `:root_attacker_party` | Resultado |
|---|---|---|---|
| Relief force vs besieger (besieger gana) | relief party | besieger party (the one doing the siege) | `:root_winner_party = besieger`, `:root_defeated_party = relief`. **No center captured** (no se llama a `script_lift_siege` ni a `script_give_center_to_faction`). El asedio **continúa normalmente**. |
| Relief force vs besieger (relief gana) | relief party | besieger party | `:root_winner_party = relief`, `:root_defeated_party = besieger`. El centro asediado se captura? **No, no se llama `script_give_center_to_faction`** porque `:root_defeated_party` es el besieger, no el centro. **Pero la siege se lifta? Tampoco.** **Aquí hay un edge case importante.** |
| Center asediado vs besieger (caso center_attack_walls_simulate) | center (garrison) | besieger (player o AI) | Si el attacker gana, `:root_defeated_party = center`, `script_lift_siege` y `script_give_center_to_faction` se llaman. |
| Sortie (defender sale a atacar al besieger) | besieger (player) | garrison (que salió) | El besieger gana, la garrison es destruida. `script_lift_siege` no se llama automáticamente (el center no es `:root_defeated_party` en este caso, es el besieger). **La siege se queda en estado "ongoing" pero el garrison está vacía.** |

### Findings

1. **El spec menciona "all the new state variables... are reset/preserved consistently across these paths".** El flujo actual de `script_game_event_simulate_battle.py`:
   - **NO toca** los slots de starvation clock (`slot_center_siege_starvation_start_hour`).
   - **NO toca** los slots de upgrades (Armería, Almacén, Defensas).
   - **NO toca** el flag `$g_player_siege_starvation_start_hour`.

   **Implicación:** los slots nuevos deben ser persistentes across battles. Si el relief gana, el asedio queda en un estado "raro" (el besieger está derrotado pero el slot_center_is_besieged_by sigue apuntando al besieger muerto). **Esto debe ser corregido.**

2. **El `script_lift_siege` se llama en dos lugares:**
   - `game_event_simulate_battle.py:573` (cuando el center es defeated, o sea el attacker gana el wall assault).
   - `mnu_castle_taken.py:48` (cuando el player toma el castle via menu).
   - `dplmc_player_center_surrender.py` (cuando el player se rinde al atacante).

   **Lo que NO se llama en:** sortie donde el garrison es destruida, relief donde el besieger es destruido. **Esto es un bug pre-existente del código de Dickplomacy (heredado de Diplomacy 4.x).** Spec 11 (esta investigación) debe documentar este edge case.

3. **Test recomendado:** cargar un save, hacer que un AI asedie un castle, que otro AI mande relief, perder la batalla del relief como besieger. Verificar:
   - ¿`slot_center_is_besieged_by` queda apuntando al besieger muerto? (Bug pre-existente)
   - ¿`slot_center_siege_starvation_start_hour` (nuevo) sobrevive? (Sí, no se toca).
   - ¿`$g_player_siege_starvation_start_hour` (nuevo) sobrevive? (Sí).

### Recomendaciones para implementación de los nuevos specs

1. **Todos los slots nuevos deben sobrevivir a través de `script_game_event_simulate_battle.py`** sin cambios. Eso es OK — el flujo no los toca.
2. **El bug pre-existente del "besiege state after relief"** (siege queda apuntando a party muerto) debe ser mencionado en el spec pero **NO resuelto en esta iteración.** Es un fix aparte.
3. **Para los specs 2-4:** si el relief gana y el center pasa a ser del relief attacker, el spec 3 (garrison surrender) no aplica (el besieger ya no está). Pero el spec 4 (player starvation) SÍ podría aplicar si el player era el besieger. **El lift_siege que llamaría el spec 4 al rendirse el player YA limpia los slots correctamente** (porque `script_lift_siege` limpia `slot_center_is_besieged_by`). **Verificar que también limpia `$g_player_besiege_town`** (lo hace, en `lift_siege.py:33-35`).
4. **Para spec 9 (catapulta):** "consumed after the battle" — debe dispararse TANTO en el assault mission como en el relief battle si el attacker gana. El relief battle usa `script_game_event_simulate_battle.py`, no el mission template. **Implementación:** agregar un check al final de la rama "center captured" (línea 515+) que resetee `slot_center_siege_catapult_built` y `slot_center_siege_catapult_consumed`. **Y** un check después del `:root_winner_party = besieger` (caso relief where attacker wins) que haga el mismo reset. **O un check en `script_lift_siege` mismo, que es llamado en ambos paths.**

### Conclusión para el spec 11

**El flujo de `script_game_event_simulate_battle` es seguro para los nuevos slots** (no los toca). **Pero hay un edge case pre-existente** (besiege state after relief loss) que NO se debe arreglar en este spec — es un fix aparte.

**Acciones para los otros specs:**
- Spec 2.A (Armería consume on use): el reset se hace en `script_lift_siege` (que es llamado en ambos paths de battle: `game_event_simulate_battle.py:573` y `mnu_castle_taken.py:48`).
- Spec 4 (player starvation): el lift_siege ya limpia `$g_player_siege_starvation_start_hour` si lo agregamos a `script_lift_siege` (ver spec 4).
- Spec 9 (catapulta): el reset se hace en `script_lift_siege` también.

### Archivos a crear / modificar
- **NO se requiere modificación de `game_event_simulate_battle.py` para soportar los nuevos specs.** Los nuevos slots se manejan en `script_lift_siege` (que ya es invocado por el flow cuando aplica).

### Dependencias
- Esta investigación es prerequisito para specs 2, 3, 4, 9. **No requiere implementación propia.**

### Complejidad
**N/A** — este spec es solo research, no código. **El output es este análisis.**

---

## Spec 12 — Investigación del trigger `auto_besiege_progress` (decidir mantener / eliminar / reemplazar)

### Objetivo
Decidir qué hacer con `source\simple_triggers\auto_besiege_progress.py`. Spec 5 (sección 5) sugiere 4 opciones: mantener como está, mantener solo distance check, eliminar totalmente, o reemplazar con un nuevo trigger distance-only.

### Estado actual — Análisis estático

`source\simple_triggers\auto_besiege_progress.py:17-46` contiene:
- **Distance check:** si distance > `raid_distance / 2`, levantar siege (líneas 27-32).
- **Warning:** si distance > `raid_distance / 3`, mostrar warning (líneas 34-37).
- **Auto-start encounter:** si `cur_hours >= g_siege_method_finish_hours` y no es de noche, `start_encounter` (líneas 39-43).
- **Force wait check:** línea 23 `(eq, "$g_siege_force_wait", 0)` para respetar el wait manual del player.

`raid_distance = 4` (constante en `module_constants.py:1519`).

`source\simple_triggers\auto_besiege_renown.py:17-38` es un trigger SEPARADO que da renown al companion con engineer skill cuando el método (ladders/tower) está listo.

**Relación entre los dos:**
- `auto_besiege_renown` da renown cuando el método está listo.
- `auto_besiege_progress` (en su rama auto-start) lanza el encuentro.
- Ambos tienen el check `(eq, "$g_siege_force_wait", 0)`.
- Ambos corren con intervals 1 y 0.25 respectivamente.

### Análisis de cada opción

#### Opción A: Mantener como está + 3 patches en `fix_besiege`
- **Pros:** menos riesgo, ya está testeado.
- **Contras:** todavía depende de `force_wait` siendo respetado. Si alguien agrega un nuevo path que cambia `force_wait` sin saber, el bug vuelve.
- **Complejidad de mantenimiento:** alta. Cualquier cambio en el flow de `mnu_castle_besiege.py` puede romper.

#### Opción B: Mantener solo distance check (eliminar auto-start encounter)
- **Pros:** elimina el bug que se está parcheando. La distance check + warning es útil (avisa al player que se alejó).
- **Contras:** el player tiene que hacer click manual en "assault" cuando el método está listo. **Cambio de UX pequeño pero notable.**
- **Verificar:** ¿el auto-start es esencial para alguna mecánica? Spec 5 pregunta: "We need to confirm that the auto-start behavior is not relied on by any other feature in Dickplomacy (e.g., story quests, scripted events)."

**Investigación necesaria:** buscar en el código si algún quest o evento asume que el encuentro se inicia automáticamente. **No encontrado en la búsqueda actual.** Pero un test manual (cargar save, construir ladders, ver si hay algún comportamiento distinto sin auto-start) es necesario.

#### Opción C: Eliminar totalmente
- **Pros:** el más simple. Sin riesgo de bugs futuros.
- **Contras:** el player pierde la distance warning (puede alejarse del asedio sin darse cuenta).
- **Recomendación:** NO. El distance warning es útil.

#### Opción D: Reemplazar con un nuevo trigger distance-only
- **Pros:** limpia el código. El nuevo trigger no tiene la rama auto-start, no depende de `force_wait` (no necesita), y es más simple.
- **Contras:** hay que renombrar/reestructurar. Riesgo de perder el renown-companion de `auto_besiege_renown.py` (que NO debe eliminarse).
- **Implementación:**
  1. Crear `source\simple_triggers\check_besiege_distance.py` con solo el distance check y warning.
  2. Marcar `auto_besiege_progress.py` como deprecated (o eliminarlo).
  3. Mantener `auto_besiege_renown.py` intacto.

### Recomendación
**Opción D (reemplazar con distance-only).** Es la opción más limpia y elimina el acoplamiento al `force_wait`. El `auto_besiege_renown.py` se mantiene (es ortogonal).

**Justificación:**
- El bug actual es porque el trigger mezcla "distance check" con "auto-start encounter" en un mismo bloque. La rama auto-start necesita leer `g_siege_method_finish_hours` y lanzar encuentros, lo cual entra en conflicto con la mecánica de `rest_for_hours_interactive` que el player usa para esperar.
- Separar las dos responsabilidades elimina la necesidad del `force_wait` check.
- El renown al companion con engineer (en `auto_besiege_renown.py`) NO debe cambiar — es una mecánica separada que funciona bien.

### Archivos a crear / modificar
- **Crear** `source\simple_triggers\check_besiege_distance.py` (NUEVO, reemplaza a `auto_besiege_progress.py` en su parte de distance):
  ```python
  check_besiege_distance_simple_triggers = [
  (0.25,
     [
        (gt, "$g_player_besiege_town", 0),
        (store_distance_to_party_from_party, ":distance", "$g_player_besiege_town", "p_main_party"),
        (try_begin),
          (gt, ":distance", raid_distance / 2),
          (str_store_party_name_link, s1, "$g_player_besiege_town"),
          (display_message, "@You have broken off your siege of {s1}."),
          (call_script, "script_lift_siege", "$g_player_besiege_town", 0),
          (assign, "$g_player_besiege_town", -1),
        (else_try),
          (ge, ":distance", raid_distance / 3),
          (map_free),
          (str_store_party_name_link, s1, "$g_player_besiege_town"),
          (display_message, "@You cannot maintain your siege of {s1} from this distance. You risk your lines breaking."),
        (try_end),
     ]),
  ]
  ```
- **Modificar** `source\simple_triggers\module_simple_triggers.py` (o donde se registren):
  - Reemplazar `auto_besiege_progress_simple_triggers` por `check_besiege_distance_simple_triggers`.
  - **Verificar** que los 3 patches en `fix_besiege` ya no son necesarios: el `force_wait` check en `mnu_castle_besiege.py:222` (wait_24_hours) ya se puede revertir de 0 a 5? **NO.** El fix de wait_24_hours (commit `cd22618`) es independiente y debe quedarse. El fix de `auto_besiege_progress.py:23` (`force_wait` check) **se puede eliminar** porque el nuevo trigger no lo necesita.
  - El fix de `auto_menu.py` (línea 22) también tiene un `force_wait` check similar. **Investigar** si es necesario mantenerlo o se puede eliminar.
- **Mantener** `source\simple_triggers\auto_besiege_renown.py` sin cambios.

### Opcodes clave
- `store_distance_to_party_from_party` (ya en uso).
- `call_script, "script_lift_siege"` (ya en uso).
- `display_message`.

### Valores numéricos
- `raid_distance = 4` (constante existente, no cambiar).
- Distances: `raid_distance / 2 = 2` y `raid_distance / 3 = 1` (valores de corte).

### Dependencias
- **Spec 4 (player starvation)** — el nuevo trigger puede ejecutar `lift_siege` cuando el player está starving. Verificar que no haya race condition con el trigger del spec 4. **Solución:** ambos chequean `$g_player_besiege_town > 0`. El primero que ejecute el lift_siege resetea la variable; el otro trigger ve la condición false y sale.

### Riesgos
1. **Eliminar el auto-start puede romper alguna quest:** investigar si `qst_join_siege_with_army` o similar depende del auto-start. **Búsqueda inicial: no se encontró dependencia.** Confirmar con test manual.
2. **El `force_wait` check se elimina en `auto_menu.py`** (el tercer patch de `fix_besiege`). **Si se elimina, ¿se reintroduce el bug?** El `auto_menu.py` parece ser un trigger diferente (¿qué hace?). **Investigar** `auto_menu.py` antes de tocarlo.
3. **`auto_besiege_renown.py` también tiene el `force_wait` check.** Si se elimina el auto-start encounter, ¿el renown todavía se otorga? **Sí**, el trigger de renown funciona en cualquier momento, no necesita que el encuentro se lance. **OK.**

### Test plan
1. Cargar save, asediar castle, construir ladders con engineer companion.
2. Verificar que el companion gana renown cuando termina el build.
3. Esperar a que termine el build: el menú `mnu_castle_besiege` debe seguir accesible, y el player debe hacer click manual en "Lead your soldiers in an assault".
4. Verificar que el distance warning aparece cuando el player se aleja > 1 unidad.
5. Verificar que el lift_siege se ejecuta cuando el player se aleja > 2 unidades.

### Complejidad
**SIMPLE** — son 30 líneas de trigger nuevo + eliminar el viejo. Recomiendo **1 commit** (con backup explícito del archivo viejo).

---

## Spec 13 — UI surface del siege plan menu (pendiente de rediseño)

### Objetivo
Spec 4 (sección 4, decisión 4) dice: "PENDING REDESIGN — the user will redesign this later. Three options were originally on the table: a new sub-menu in mnu_castle_besiege, a presentation (overlay), or a dialog with the player."

**Output del spec:** Solo listar las opciones. NO implementar.

### Estado actual
`source\game_menus\mnu_castle_besiege.py` tiene un menú con 10 opciones (incluyendo `cheat_castle_lead_attack`, `cheat_conquer_castle`, `lift_siege`, etc.). Las opciones de construcción de asedio (`build_ladders`, `build_siege_tower`) ya disparan sub-menus (`mnu_construct_ladders.py`, `mnu_construct_siege_tower.py`).

### Opciones a considerar

#### Opción 1: Sub-menú en `mnu_castle_besiege` (estilo Brytenwalda)
- **Patrón:** Agregar una opción `"Open siege plan menu"` que `jump_to_menu, "mnu_siege_plan"` (NUEVO menu).
- **Contenido del nuevo menu:**
  - Build sanitation (spec 7)
  - Send for foraging (spec 8)
  - Build catapult (spec 9)
  - Build artillery (spec 6)
  - Show siege status (food, days left, upgrades active)
  - Go back
- **Pros:** consistente con el patrón de `build_ladders` / `build_siege_tower`. Las opciones individuales siguen siendo sub-menus.
- **Contras:** agrega un nivel de profundidad al menu. UX: el player tiene que hacer 2 clicks para llegar a la acción.

#### Opción 2: Presentation overlay (estilo `prsnt_budget_report`)
- **Patrón:** Una presentación que se superpone al menú actual. Botones en la presentación, no en el menú.
- **Pros:** visualmente más rico. Permite mostrar imágenes, status numéricos, etc.
- **Contras:** las presentations son código complejo (TGF / Overlays XML). Requiere assets visuales.

#### Opción 3: Dialog con un NPC del campamento
- **Patrón:** Un companion en el siege camp habla con el player. Las opciones son las acciones.
- **Pros:** narrativa integrada. Consistente con la mecánica de "Talk to your companions" que ya existe.
- **Contras:** requiere que el player tenga un companion en el party. Si no, no funciona. **Limitación importante.**

#### Opción 4 (no listada en el spec): Agregar opciones planas al `mnu_castle_besiege` actual
- **Patrón:** en vez de un sub-menú, agregar 4 opciones nuevas al final del menu actual (sanidad, foraging, catapult, artillery).
- **Pros:** mínimo cambio, una pantalla menos de UI.
- **Contras:** inflar el menu actual (ya tiene 10 opciones, pasaría a 14+). UX crowded.

### Recomendación (para discusión con Marlon)

**Opción 1 (sub-menú) + Opción 4 híbrida:**
- Las opciones que se usan con frecuencia (build ladders, build tower, lead attack) quedan en `mnu_castle_besiege` como están.
- Las opciones nuevas (sanidad, foraging, catapult, artillery) van a un sub-menú `mnu_siege_plan` para no inflar el menu principal.
- El sub-menú muestra status: food, days, upgrades activos, garrison size.

**Razones:**
- Consistente con el patrón existente de `mnu_construct_ladders` (que es un sub-menu).
- No requiere assets visuales nuevos (Opción 2 es costly).
- No depende de companions (Opción 3 es limitado).
- Permite que `mnu_siege_plan` crezca a futuro (Brytenwalda-style opciones como circunvalation, port blocking, etc.) sin tocar el menu principal.

### Decisión: PENDIENTE

**Output del spec 13:** esto es solo el listado de opciones. **No implementar hasta que Marlon decida.** El plan de implementación detallado se hará DESPUÉS de la decisión.

### Archivos a crear / modificar
- **NUEVO** `source\game_menus\mnu_siege_plan.py` (cuando se decida).
- **Modificar** `source\game_menus\mnu_castle_besiege.py` (cuando se decida).
- **Modificar** `source\ids\ID_menus.py` (agregar el menu ID).

### Dependencias
- Las opciones individuales del sub-menu dependen de los specs 6, 7, 8, 9 ya implementados. El sub-menu es el último en implementarse.

### Complejidad
**SIMPLE a MEDIUM** — depende de la opción elegida. Opción 1 es SIMPLE. Opción 2 es MEDIUM (requiere presentation). Opción 3 es SIMPLE pero limitado.

---

## Tabla resumen

| # | Spec | Complejidad | Archivos a tocar | Dependencias | Estado |
|---|---|---|---|---|---|
| 1 | process_sieges: food calc con prosperity + garrison + upgrades | **MEDIUM** | `source\scripts\center_get_food_consumption.py`, `source\simple_triggers\process_sieges.py`, `source\module_constants.py` (slots + constantes) | Spec 2 (slots de upgrades), Spec 3 (cascade usa `:town_food_store`) | Pendiente |
| 2 | Upgrades: Armería / Almacén / Defensas | **MEDIUM** | `source\module_constants.py` (3 slots), `source\scripts\get_improvement_details.py`, `source\game_menus\mnu_center_improve.py`, `source\scripts\center_upgrades.py` | Spec 1, Spec 6, Spec 9 | Pendiente |
| 3 | Cascade starvation garrison: herido → 24h → rendición | **MEDIUM** | `source\scripts\process_sieges.py`, `source\module_constants.py` (slot + constantes), `source\ids\ID_strings.py` | Spec 1 | Pendiente |
| 4 | Starve-out player: herido → 24h → cancel siege | **MEDIUM** | `source\simple_triggers\player_siege_starvation.py` (NUEVO), `source\module_constants.py` (vía `variables.txt`), `source\scripts\lift_siege.py`, `source\game_menus\mnu_castle_besiege.py` | Spec 3, Spec 12 | Pendiente |
| 5 | Minimum besieger force: power >= garrison | **MEDIUM** | `source\game_menus\mnu_castle_besiege.py` (header conditions), `source\scripts\calculate_center_assailability_score.py`, `source\scripts\npc_decision_checklist_evaluate_enemy_center_for_attack.py`, `source\ids\ID_strings.py`, `source\module_constants.py` | Spec 12 | Pendiente |
| 6 | Artillería (3× arrows/bolts) | **COMPLEX** | `source\game_menus\mnu_build_artillery.py` (NUEVO), `source\game_menus\mnu_castle_besiege.py`, `source\simple_triggers\auto_besiege_progress.py`, `source\module_mission_templates.py`, `source\scripts\game_event_simulate_battle.py` (opcional), `source\module_constants.py` | Spec 2.A (Armería counter), Spec 9 | Pendiente |
| 7 | Sanidad: 2 días sin → 1/3 herido/día | **MEDIUM** | `source\game_menus\mnu_build_sanitation.py` (NUEVO), `source\game_menus\mnu_castle_besiege.py`, `source\scripts\process_sieges.py`, `source\module_constants.py` (slot + constantes), `source\ids\ID_strings.py` | Spec 1 | Pendiente |
| 8 | Foraging quest template | **MEDIUM** | `source\scripts\setup_siege_foraging_quest.py` (NUEVO), `source\simple_triggers\siege_foraging_quest_check.py` (NUEVO), `source\game_menus\mnu_castle_besiege.py`, `source\ids\ID_quests.py`, `source\ids\ID_strings.py`, `source\module_constants.py`, `source\scripts\abort_quest.py` | Spec 4, Spec 7 | Pendiente |
| 9 | Catapulta atacante: +X% damage, single-use | **COMPLEX** | `source\game_menus\mnu_construct_catapult.py` (NUEVO), `source\game_menus\mnu_castle_besiege.py`, `source\simple_triggers\auto_besiege_progress.py`, `source\module_mission_templates.py`, `source\scripts\game_event_simulate_battle.py`, `source\module_constants.py` (slot + constantes), `source\ids\ID_strings.py` | Spec 2.A (counter), Spec 6 | Pendiente |
| 10 | Trigger starvation del player (vinculado a 2.4) | **MEDIUM** | Idéntico a Spec 4 | Spec 4 (es el mismo) | Resuelto por Spec 4 |
| 11 | Investigación `script_game_event_simulate_battle` | **N/A** | `source\scripts\game_event_simulate_battle.py` (sin cambios, solo documentado) | Prereq para Specs 2, 3, 4, 9 | Investigación completa (este doc) |
| 12 | Decisión sobre `auto_besiege_progress` | **SIMPLE** | `source\simple_triggers\check_besiege_distance.py` (NUEVO), `source\simple_triggers\module_simple_triggers.py`, posiblemente `source\simple_triggers\auto_menu.py` | Spec 4 (race condition check), Spec 5 | Pendiente (recomendado: Opción D) |
| 13 | UI surface del siege plan menu | **SIMPLE a MEDIUM** | `source\game_menus\mnu_siege_plan.py` (NUEVO, cuando se decida), `source\game_menus\mnu_castle_besiege.py`, `source\ids\ID_menus.py` | Specs 6, 7, 8, 9 (las opciones) | Pendiente decisión de Marlon |

### Orden de implementación sugerido (1×1)

1. **Spec 12** (reemplazar `auto_besiege_progress`) — SIMPLE, prerequisito para otros.
2. **Spec 1** (fórmula de food con slots vacíos) — sienta las bases.
3. **Spec 11** (investigación) — ya está hecho, no requiere implementación.
4. **Spec 5** (minimum besieger force) — bloquea la entrada a asedios absurdos.
5. **Spec 2.A** (Defensas, la más simple de los upgrades) — primero de los 3 upgrades.
6. **Spec 2.B** (Almacén) — wire-up con Spec 1.
7. **Spec 2.C** (Armería) — single-use, requiere reset en lift_siege.
8. **Spec 3** (cascade starvation garrison) — depende de Spec 1.
9. **Spec 4 + 10** (player starvation trigger) — depende de Spec 12.
10. **Spec 7** (sanidad) — depende de Spec 1.
11. **Spec 8** (foraging quest) — depende de Spec 4.
12. **Spec 6** (artillería) — depende de Spec 2.A.
13. **Spec 9** (catapulta) — depende de Spec 6.
14. **Spec 13** (UI surface) — depende de Marlon's decision; puede ser al final o entre medio.

### Convenciones de implementación

- **Backup antes de cada edit:** `<file>.<UTC-timestamp>.bak` junto al original.
- **Save-compat:** slots al final de `module_constants.py`, globals al final de `variables.txt`, quest IDs al final de `ID_quests.py`, strings al final de `ID_strings.py`, menu IDs al final de `ID_menus.py`.
- **Cada spec = al menos 1 commit, idealmente 1-2 commits chicos (1×1).**
- **`compile.bat` después de cada edit.**
- **Test in-game después de cada commit antes del siguiente.**

### Riesgos globales del set completo

1. **Save compat:** si cualquier slot/global se inserta en el medio en vez de al final, se rompen saves existentes. **Verificar el orden antes de mergear.**
2. **Test de regression mínimo:** después de implementar todos los specs, hacer un save con un asedio en curso y verificar que:
   - El menú de asedio sigue accesible.
   - El food consumption funciona como antes (con upgrades = 0).
   - El distance check sigue funcionando.
   - El renown al engineer companion sigue funcionando.
3. **Performance:** varios triggers nuevos corren cada 14-24h con loops sobre walled_centers (~50 centers). El CPU cost es bajo pero medible. Si se nota lag, consolidar en un solo trigger "process_siege_v2".

---

---

# Addendum — Re-análisis de código no explorado (2026-09-05)

**Origen:** Re-análisis solicitado por el usuario ("Buscar código que no leí"). Archivos leídos que no se habían explorado en el primer pase:

- `source/game_menus/mnu_center_manage.py`
- `source/game_menus/mnu_center_improve.py`
- `source/simple_triggers/decide_faction_ais.py`
- `source/simple_triggers/decide_faction_ai_flag.py`
- `source/simple_triggers/init_ai_calculation.py`
- `source/simple_triggers/hero_wealth_hiring.py`
- `source/simple_triggers/auto_menu.py`
- `source/scripts/process_hero_ai.py`
- `source/scripts/party_set_ai_state.py`
- `source/scripts/npc_decision_checklist_party_ai.py` (alrededor de líneas 920-947)
- `source/scripts/init_ai_calculation.py`
- `source/scripts/cf_select_random_walled_center_with_faction_and_owner_priority_no_siege.py`
- `source/scripts/party_calculate_strength.py`
- `source/game_menus/mnu_castle_attack_walls_simulate.py`
- `source/game_menus/mnu_castle_attack_walls_with_allies_simulate.py`
- `source/game_menus/mnu_join_siege_outside.py`
- `source/game_menus/mnu_join_order_attack.py`
- `source/module_mission_templates.py` (líneas 6260-6587, 3650-3700 — missions `castle_attack_walls_*` y `common_siege_refill_ammo`)

## A1. Hallazgos críticos que cambian el resolution original

### A1.1 — Spec 5 (minimum besieger force) **YA EXISTE** en la AI, pero con un threshold MUY diferente al propuesto

**Encontrado en `source/scripts/npc_decision_checklist_party_ai.py:925-947`:**

```python
(try_for_range, ":walled_center", walled_centers_begin, walled_centers_end),
    (store_faction_of_party, ":walled_center_faction", ":walled_center"),
    (store_relation, ":relation", ":faction_no", ":walled_center_faction"),
    (lt, ":relation", 0),

    (party_get_slot, ":center_cached_strength", ":walled_center", slot_party_cached_strength),
    (val_mul, ":center_cached_strength", 3),
    (val_mul, ":center_cached_strength", 2),     # center * 3 * 2 = center * 6

    (lt, ":center_cached_strength", ":party_cached_strength"),
    (lt, ":center_cached_strength", 750),

    ...
    (assign, ":action", spai_besieging_center),
```

**Traducción:** un lord AI solo decide atacar un centro si su `cached_strength` es **MAYOR que 6× la strength del centro** Y la strength del centro es **MENOR a 750** (cap absoluto).

**Implicación para spec 5:** El spec 5 proponía un threshold de 1:1 (`party >= garrison`). El código real es 6:1. **Esto es una discrepancia importante.**

**Recomendación:** el spec 5 no debe cambiar el comportamiento de la AI (ya está implementado con un threshold razonable). Lo que FALTA es:
1. **Aplicar el mismo threshold al PLAYER** (en `mnu_castle_besiege.py` header conditions).
2. **Aplicar el threshold también en el momento de INICIAR la siege** (no solo al decidir), en `process_hero_ai.py:35-46` antes de que se setee `slot_center_is_besieged_by`.

**Threshold propuesto (revisado):** seguir con 1:1 para el player (más permisivo que la AI porque el player puede compensar con habilidad). Para la AI, no tocar (6:1 ya funciona).

**Archivo nuevo a tocar para spec 5:** `source/scripts/process_hero_ai.py` línea 35 (agregar check de `party_cached_strength * 6 > center_cached_strength` antes del `party_set_slot, ":ai_object", slot_center_is_besieged_by, ":party_no"`). Esto es un fix que faltaba en el resolution original.

### A1.2 — Spec 6 (Artillería) tiene un hook directo en mission templates: `common_siege_refill_ammo`

**Encontrado en `source/module_mission_templates.py:3652-3666`:**

```python
common_siege_refill_ammo = (
  120, 0, 0, [],
  [#refill ammo of defenders every two minutes.
    (get_player_agent_no, ":player_agent"),
    (try_for_agents,":cur_agent"),
      (neq, ":cur_agent", ":player_agent"),
      (agent_is_alive, ":cur_agent"),
      (agent_is_human, ":cur_agent"),
      (agent_get_team, ":agent_team", ":cur_agent"),
      (this_or_next|eq, ":agent_team", "$defender_team"),
      (eq, ":agent_team", "$defender_team_2"),
      (agent_refill_ammo, ":cur_agent"),
    (try_end),
    ])
```

**El opcode `agent_refill_ammo` existe** y ya se usa para refill de DEFENSORES cada 2 minutos. **Para spec 6 (Artillería del atacante), la implementación más limpia es agregar un nuevo trigger análogo que refill attackers' ammo cuando el flag está activo.**

**Recomendación para spec 6 (actualizada):**
- NO modificar `common_siege_refill_ammo` (afecta a todos los centros, no a uno específico).
- **Crear** `common_siege_attacker_refill_ammo = (...)` con la misma estructura pero para `$attacker_team` y `$attacker_team_2`.
- **Condicionar** con un check de slot: si `slot_center_siege_artillery_built == 1` para el center siendo asediado, refillar attackers.
- **Llamarlo** en los missions `castle_attack_walls_belfry`, `castle_attack_walls_ladder`, `castle_attack_walls_defenders_sally` (líneas 6387, 6492, 6260).

**Esto es SIGNIFICATIVAMENTE más simple que la propuesta original del spec 6** (que sugería modificar mission templates con `set_party_battle_mode` o similar). La técnica ya existe en el código; solo hay que copiarla y filtrarla por el flag.

**Complejidad del spec 6 baja de COMPLEX a MEDIUM.**

### A1.3 — Spec 9 (Catapulta) **también afecta a los menus de auto-resolve**, no solo al mission template

**Encontrado en `source/game_menus/mnu_castle_attack_walls_simulate.py:29-43` y `mnu_castle_attack_walls_with_allies_simulate.py:28-37`:**

```python
(call_script, "script_party_calculate_strength", "p_main_party", 1),
(assign, ":player_party_strength", reg0),
(val_div, ":player_party_strength", 10),

(call_script, "script_party_calculate_strength", "$g_encountered_party", 0),
(assign, ":enemy_party_strength", reg0),
(val_div, ":enemy_party_strength", 4),

(inflict_casualties_to_party_group, "p_main_party", ":enemy_party_strength", "p_temp_casualties"),
```

**El damage bonus de la catapulta (spec 9) debe aplicarse TANTO en el mission template (`mt_castle_attack_walls_*`) como en estos dos menus de auto-resolve.** Si solo se aplica en el mission template, el player que elige "order soldiers to attack while you stay back" no recibe el bonus.

**Recomendación para spec 9 (actualizada):**
- Modificar `mnu_castle_besiege.py:248-250` para incluir el bonus de catapulta en `set_battle_advantage` (esto ya estaba en la propuesta).
- **ADEMÁS**, en `mnu_castle_attack_walls_simulate.py:33` y `mnu_castle_attack_walls_with_allies_simulate.py:37`, multiplicar `:enemy_party_strength` por `(100 / catapult_damage_percent)` (o sea, REDUCIR la strength del enemigo porque la catapulta hace más daño). El jugador inflige más casualties al enemigo.
- Reset del flag de catapulta en `lift_siege` (esto ya estaba en la propuesta).

### A1.4 — Spec 2 (Upgrades) **iteración automática del menú** depende del rango de slots

**Encontrado en `source/game_menus/mnu_center_manage.py:23-50`:**

```python
(try_begin),
    (party_slot_eq, "$g_encountered_party", slot_party_type, spt_village),
    (assign, ":begin", village_improvements_begin),  # = 130
    (assign, ":end", village_improvements_end),       # = 135
(else_try),
    (assign, ":begin", walled_center_improvements_begin),  # = 134
    (assign, ":end", walled_center_improvements_end),       # = 136
    ...
(try_end),

(try_for_range, ":improvement_no", ":begin", ":end"),
    (party_slot_ge, "$g_encountered_party", ":improvement_no", 1),
    (val_add,  ":num_improvements", 1),
    (call_script, "script_get_improvement_details", ":improvement_no"),
    ...
(try_end),
```

**Y `source/module_constants.py:498-502`:**
```python
village_improvements_begin = slot_center_has_manor        # 130
village_improvements_end          = 135
walled_center_improvements_begin = slot_center_has_messenger_post  # 134
walled_center_improvements_end               = 136
```

**Implicación CRÍTICA para spec 2:**

Si agrego los 3 nuevos slots **fuera del rango 134-136**, el menú de "Manage Center" **NO los muestra** automáticamente. El jugador construye el upgrade, el slot pasa a 1, pero el menú no lo lista.

Si los agrego **dentro del rango 134-136** (entre los existentes), rompo save-compat.

**Solución propuesta (NUEVA, no estaba en el resolution original):**

**Opción A (recomendada):** Agregar los 3 nuevos slots al FINAL (después del 136, ej. 216-218 como se propuso originalmente) Y modificar el loop de `mnu_center_manage.py` para iterar específicamente sobre ellos:

```python
# Después del loop existente
(try_for_range, ":improvement_no", slot_center_has_armeria, slot_center_has_defensas + 1),
    (party_slot_ge, "$g_encountered_party", ":improvement_no", 1),
    (val_add, ":num_improvements", 1),
    (call_script, "script_get_improvement_details", ":improvement_no"),
    ...
(try_end),
```

**Opción B:** Agregar los 3 slots **dentro** del rango (e.g. 135.5, 135.6, 135.7 — no es posible, slots son enteros) o como 134.5 — tampoco posible. **Esta opción es INVÁLIDA.**

**Opción C:** Cambiar `walled_center_improvements_end` a un valor mayor (e.g. 219). **Rompe save-compat si algún save tiene un improvement en construcción con índice antiguo.** El `slot_center_current_improvement` guardaría el valor viejo y el nuevo rango no lo cubriría. **NO recomendado.**

**Recomendación final: Opción A.** Modificar `mnu_center_manage.py:40-50` para hacer un loop explícito adicional sobre los 3 nuevos slots.

**Archivo nuevo a tocar para spec 2:** `source/game_menus/mnu_center_manage.py` (líneas 40-50). El resolution original NO lo mencionaba.

### A1.5 — Spec 2 (Upgrades) **el costo y tiempo se calculan automáticamente** en `mnu_center_improve.py`

**Encontrado en `source/game_menus/mnu_center_improve.py:28-36`:**

```python
(store_sub, ":multiplier", 20, ":max_skill"),
(val_mul, ":improvement_cost", ":multiplier"),
(val_div, ":improvement_cost", 20),

(store_div, ":improvement_time", ":improvement_cost", 100),
(val_add, ":improvement_time", 3),
```

**El costo se multiplica por `(20 - engineer_skill) / 20`** y el tiempo es `cost / 100 + 3` días. **Los costos placeholder que puse en el resolution original (8,000 / 12,000 / 15,000 denars) son el costo BASE; el real es modificado por engineer skill del constructor.**

**Implicación:** los costos placeholder deben ser **validados con la fórmula existente**, no usados directamente. Si el engineer del player es nivel 10, el costo efectivo es `(20-10)/20 = 50%` del placeholder. Si es nivel 0, es 100%.

**Recomendación:** dejar los placeholders (8K/12K/15K) pero documentar que se aplican ANTES del modifier de engineer skill. **No requiere código nuevo**, pero el resolution original no lo aclaraba.

### A1.6 — Spec 2 (Upgrades) **mecánica de cancelación ya existe** y debe respetarse

**Encontrado en `source/game_menus/mnu_center_manage.py:140-173`:**

```python
("center_cancel_build",[(eq, reg6, 1),],
"Cancel building the {s7}.",
[
    (call_script, "script_change_center_prosperity", "$current_town", -4),
    (call_script, "script_change_player_relation_with_center", "$current_town", -2),
    (party_set_slot, "$current_town", slot_center_current_improvement, 0),
    ...
    (store_current_hours, ":cur_hours"),
    (val_sub, ":hours_left", ":cur_hours"),
    (val_mul, ":hours_left", 15), #a paltry sum
    ...
    (troop_add_gold, ":merchant_troop", ":hours_left"),  # refund = hours_left * 15
```

**Cancelar un upgrade cuesta `prosperity -4` y `relation -2`, y devuelve `hours_left * 15` denars al merchant.** Aplica automáticamente a cualquier upgrade. No requiere código nuevo para spec 2.

**Implicación:** el resolution original no lo mencionaba. **No requiere código**, pero los placeholders de costo deben ser tales que el refund sea razonable (15 denars/hora = 360 denars/día).

### A1.7 — Spec 12 (auto_besiege_progress) — el `force_wait` check también está en `auto_menu.py`

**Encontrado en `source/simple_triggers/auto_menu.py:28-40`:**

```python
(try_begin),
    (gt, "$g_last_rest_center", 0),
    (eq, "$g_siege_force_wait", 0),  # <-- EL TERCER PATCH
    (party_get_battle_opponent, ":besieger_party", "$g_last_rest_center"),
    (gt, ":besieger_party", 0),
    (store_faction_of_party, ":encountered_faction", "$g_last_rest_center"),
    ...
    (start_encounter, "$g_last_rest_center"),
    (rest_for_hours, 0, 0, 0), #stop resting
(else_try),
```

**Y en líneas 59-61:**
```python
#else_try),  ### Comment out this entire else_try
#  (ge,"$auto_besiege_town",1), ### Here
#  (start_encounter, "$auto_besiege_town"), ###And here, too
```

**¡Hallazgo importante!** El auto-besiege-town **YA ESTÁ COMENTADO** en `auto_menu.py`. El código original (de Diplomacy 4.x) tenía la lógica de auto-start encounter dentro de `auto_menu.py`, no en un trigger separado. **Lily la movió a `auto_besiege_progress.py` cuando portó features de Brytenwalda.**

**Implicación para spec 12 (actualizada):**

- El spec 12 está incompleto. Dice "eliminar `auto_besiege_progress.py`", pero **la lógica original vivía en `auto_menu.py` y fue movida**. Si la movemos de vuelta, hay que **re-descomentar** las líneas 59-61 de `auto_menu.py`.
- **O ALTERNATIVAMENTE**, dejar el nuevo trigger distance-only (`check_besiege_distance.py`) y **NO tocar `auto_menu.py`** (la rama auto-besiege sigue comentada, no hace nada). **Esta es la opción más segura.**

**Recomendación revisada para spec 12:** **Opción D + NO tocar `auto_menu.py`**. La rama `auto_besiege_town` ya está comentada, no hay riesgo. El único `force_wait` check que queda es en `auto_menu.py:30`, y ese protege al player de un encounter forzado durante el rest, NO está relacionado con el auto-start. **MANTENER ese check.**

**Conclusión:** el spec 12 del resolution original **NO debe tocar `auto_menu.py`**. La frase "El fix de `auto_menu.py` (línea 22) también tiene un `force_wait` check similar. **Investigar** si es necesario mantenerlo o se puede eliminar." se responde: **MANTENERLO**, es independiente del bug del auto-besiege.

### A1.8 — Spec 11 (game_event_simulate_battle) — INCOMPLETO: falta `process_hero_ai.py`

El resolution original solo investigó `game_event_simulate_battle.py`. **Falta investigar `process_hero_ai.py`**, que es donde la AI **inicia** una siege (no la simula). Línea 33-46:

```python
(try_begin),
    (eq, ":ai_state", spai_besieging_center),
    (try_begin),
        (party_slot_eq, ":ai_object", slot_center_is_besieged_by, -1),
        (store_distance_to_party_from_party, ":distance", ":party_no", ":ai_object"),
        (lt, ":distance", 3),
        (try_begin),
            (party_slot_eq, ":party_no", slot_party_ai_state, spai_accompanying_army),
            (party_get_slot, ":commander_party", ":party_no", slot_party_ai_object"),
            (party_set_slot, ":ai_object", slot_center_is_besieged_by, ":commander_party"),
        (else_try),
            (party_set_slot, ":ai_object", slot_center_is_besieged_by, ":party_no"),
        (try_end),
```

**Esta es la línea de inicio de una siege por AI.** Aquí es donde se setea `slot_center_is_besieged_by` y `slot_center_siege_begin_hours`, y se muestra la notificación `mnu_notification_center_under_siege`.

**Implicación para spec 11:** este es OTRO punto donde se setean slots relacionados con siege. **No estaba en el resolution original.**

**Slots seteados en `process_hero_ai.py:35-46`:**
- `slot_center_is_besieged_by` (sí, mencionado).
- `slot_center_siege_begin_hours` (NO mencionado en spec 11).

**Implicación para spec 3 (cascade starvation) y spec 4 (player starvation):**

El clock de starvation debería arrancar cuando el siege_begin_hours se setea, no cuando el food llega a 0. **Esto evita que el clock arranque si el center se queda sin food ANTES de ser asediado (por prosperity caída).**

**Recomendación revisada para spec 3 y 4:** setear el starvation clock en `process_hero_ai.py:46` (`party_set_slot, ":ai_object", slot_center_siege_begin_hours, ":cur_hours"`) en lugar de en `process_sieges.py` cuando food llega a 0. **Esto es un cambio pequeño pero importante.**

### A1.9 — `slot_party_cached_strength` está STALE; re-calcular fresco en menu conditions

**Encontrado en `source/scripts/init_ai_calculation.py:25-73`:**

El script recalcula strengths para todos los parties durante la AI recalculation. Pero la AI recalc solo corre cada 6h (`process_siege_ai.py:23` setea `$g_recalculate_ais = 1` cada 6h). **Para ese momento, el player pudo haber reclutado/upgradeado/sufrido casualties, así que `slot_party_cached_strength` para `p_main_party` puede estar desactualizado por hasta 6h.**

**Encontrado en `source/scripts/party_calculate_strength.py:23-56`:**

El script es CHEAP (loop sobre stacks, ~10-20 ops cada uno, típico party size 10-30). Llamarlo en el menu condition es OK performance-wise.

**Implicación para spec 5 (menu condition en `mnu_castle_besiege.py`):**

El resolution original proponía usar `slot_party_cached_strength`. **NO recomendado.** Llamar `script_party_calculate_strength` directamente:

```python
(call_script, "script_party_calculate_strength", "p_main_party", 0),
(assign, ":player_power", reg0),
(call_script, "script_party_count_fit_for_battle", "$g_encountered_party", 0),
(assign, ":garrison_power", reg0),
```

O usar `script_dplmc_party_calculate_strength_in_terrain` si terrain advantage está habilitado.

**Recomendación:** el resolution original debería haber mencionado esto. Actualizarlo.

### A1.10 — Spec 8 (Foraging) tiene un template de quest ya usado por AI lords: `qst_deliver_cattle_to_army`

**Encontrado en `source/simple_triggers/deliver_cattle.py:38-58` y `source/scripts/get_quest.py` (mencionado pero no explorado a fondo):**

`qst_deliver_cattle_to_army` ya usa la mecánica de "traer X al leader de un army". El flow:

1. AI lord necesita tropas → quest se activa.
2. Cattle se acerca al target_party (el lord) → counter aumenta.
3. Cuando counter >= target, quest succeeds.

**Para spec 8 (Foraging), el patrón es 95% el mismo.** Solo cambia el target (un centro asediado en vez de un lord party) y el item (food en vez de cattle).

**Recomendación revisada para spec 8:** **reusar el slot `slot_quest_giver_troop` y la mecánica de `deliver_cattle.py:38-58`**. El trigger `siege_foraging_quest_check.py` puede ser COPIA de `deliver_cattle.py:38-58` con el target siendo el centro asediado y el item siendo food (no cattle).

**Implicación:** el resolution original tenía un plan correcto pero no mencionó que el patrón ya existe. **No requiere código nuevo en el sense de "diseñar desde cero"** — es copy-paste-modify.

**Pero el resolution original proponía que el food se suma al `slot_party_food_store` del CENTRO asediado. Esto es un error conceptual.** El food del centro asediado es de la GARRISON, no del player. El player usa `consume_food.py` que consume de su inventory (`trp_player`).

**Recomendación revisada para spec 8 (delivery target):**

El food debe sumarse al INVENTARIO DEL PLAYER (`trp_player` inventory), NO al `slot_party_food_store` del centro. Esto requiere modificar `consume_food.py` o agregar items al inventario via `troop_add_items`.

**Pseudo-código del trigger revisado:**

```python
# En siege_foraging_quest_check.py
(try_begin),
    (check_quest_active, "qst_bring_food_to_siege"),
    (quest_get_slot, ":target_amount", "qst_bring_food_to_siege", slot_quest_target_amount),
    (quest_get_slot, ":current_state", "qst_bring_food_to_siege", slot_quest_current_state),
    (store_sub, ":left", ":target_amount", ":current_state"),
    # Cuando el player llega cerca del centro asediado, sumar food
    (store_distance_to_party_from_party, ":dist", "p_main_party", "$g_player_besiege_town"),
    (lt, ":dist", 5),
    (try_for_range, ":food_item", food_begin, food_end),
        (troop_add_items, "trp_player", ":food_item", ":left"),
    (try_end),
    (quest_set_slot, "qst_bring_food_to_siege", slot_quest_current_state, ":target_amount"),
    (call_script, "script_succeed_quest", "qst_bring_food_to_siege"),
(try_end),
```

**Esto es un delta importante respecto al resolution original.**

## A2. Tabla de archivos nuevos identificados (no en el resolution original)

| Spec | Archivos que el resolution mencionó | Archivos NUEVOS a agregar |
|---|---|---|
| 1 | `center_get_food_consumption.py`, `process_sieges.py`, `module_constants.py` | (ninguno nuevo) |
| 2 | `get_improvement_details.py`, `mnu_center_improve.py`, `center_upgrades.py` | **`mnu_center_manage.py`** (líneas 40-50 — loop explícito sobre los 3 nuevos slots) |
| 3 | `process_sieges.py`, `module_constants.py`, `ID_strings.py` | **`process_hero_ai.py`** (setear starvation clock al iniciar siege) |
| 4 | `player_siege_starvation.py` (NUEVO), `lift_siege.py`, `mnu_castle_besiege.py` | (igual) |
| 5 | `mnu_castle_besiege.py`, `calculate_center_assailability_score.py`, `npc_decision_checklist_evaluate_enemy_center_for_attack.py` | **`process_hero_ai.py`** (check de power antes de iniciar siege AI), **`party_calculate_strength.py`** (NO requiere cambio, pero hay que llamarlo fresh) |
| 6 | `mnu_build_artillery.py` (NUEVO), `mnu_castle_besiege.py`, `auto_besiege_progress.py`, `module_mission_templates.py` | **`module_mission_templates.py`** (nuevo `common_siege_attacker_refill_ammo`, sin modificar el existente) |
| 7 | `mnu_build_sanitation.py` (NUEVO), `mnu_castle_besiege.py`, `process_sieges.py` | (igual) |
| 8 | `setup_siege_food_quest.py` (NUEVO), `siege_foraging_quest_check.py` (NUEVO) | **Revisar `deliver_cattle.py`** (patrón a reusar) — **NO requiere nuevo trigger, modificar el existente** |
| 9 | `mnu_construct_catapult.py` (NUEVO), `mnu_castle_besiege.py`, `auto_besiege_progress.py`, `module_mission_templates.py` | **`mnu_castle_attack_walls_simulate.py`**, **`mnu_castle_attack_walls_with_allies_simulate.py`** (aplicar damage bonus también en auto-resolve) |
| 10 | (idéntico a spec 4) | (igual) |
| 11 | (research only) | **`process_hero_ai.py`** mencionado como punto de inicio de siege — faltaba en el resolution original |
| 12 | `check_besiege_distance.py` (NUEVO), `module_simple_triggers.py` | **NO tocar `auto_menu.py`** (la rama `auto_besiege_town` ya está comentada) |
| 13 | `mnu_siege_plan.py` (NUEVO), `mnu_castle_besiege.py`, `ID_menus.py` | (igual) |

## A3. Discrepancias entre el spec original y el código real

| Spec | Lo que dice el spec | Lo que el código ya tiene | Delta |
|---|---|---|---|
| 5 (AI power check) | Threshold 1:1 (`party >= garrison`) | Threshold 6:1 (`party * 1 > center * 6`) Y `center < 750` | **NO cambiar el threshold AI** (6:1 es razonable). Solo aplicar al player y al momento de iniciar (no solo decidir). |
| 2 (upgrades menu) | Asumir que el menú los muestra automáticamente | El menú itera `walled_center_improvements_begin..end` (134..136). Slots fuera de este rango no se muestran. | **Modificar `mnu_center_manage.py`** para iterar los nuevos slots explícitamente. |
| 12 (auto_menu) | "investigar si `auto_menu.py` se puede tocar" | `auto_menu.py:59-61` tiene `auto_besiege_town` COMENTADO. La rama ya está deshabilitada. | **NO tocar `auto_menu.py`**. El check `force_wait = 0` en línea 30 es independiente y debe quedarse. |
| 11 (spec investigation) | Solo `game_event_simulate_battle.py` | `process_hero_ai.py:33-46` también setea `slot_center_is_besieged_by` y `slot_center_siege_begin_hours` | **Investigar también `process_hero_ai.py`**. Es el lugar donde se inicia la siege (no donde se simula). |
| 5 (cached_strength) | Usar `slot_party_cached_strength` para menu check | El slot se actualiza solo en AI recalc (cada 6h). Stale. | **Llamar `script_party_calculate_strength` fresh** en el menu condition. |
| 8 (foraging target) | Sumar al `slot_party_food_store` del centro asediado | El food del centro es de la garrison, no del player. El player consume de `trp_player` inventory. | **Sumar al inventory del player** (`troop_add_items`). |

## A4. Recalibración de complejidad (post-re-análisis)

| Spec | Complejidad original (resolution) | Complejidad revisada (addendum) | Razón |
|---|---|---|---|
| 1 | MEDIUM | MEDIUM (sin cambio) | — |
| 2 | MEDIUM | **MEDIUM+** | Agrega touch a `mnu_center_manage.py` (loop explícito) que no estaba en el resolution. |
| 3 | MEDIUM | **MEDIUM+** | Agrega touch a `process_hero_ai.py` (setear clock al iniciar siege, no al llegar a 0 food). |
| 4 | MEDIUM | MEDIUM (sin cambio) | — |
| 5 | MEDIUM | **MEDIUM (pero con delta importante)** | El check AI ya existe con threshold 6:1 (no 1:1 como decía el spec). Hay que aplicar al player + al momento de iniciar. |
| 6 | COMPLEX | **MEDIUM** | Se puede usar el patrón `common_siege_refill_ammo` existente, solo agregar `common_siege_attacker_refill_ammo`. |
| 7 | MEDIUM | MEDIUM (sin cambio) | — |
| 8 | MEDIUM | **MEDIUM (más simple)** | Se puede reusar `deliver_cattle.py` directamente. Pero hay un error conceptual en el target (food debe ir al player, no al centro). |
| 9 | COMPLEX | **COMPLEX+** | Se agregan 2 menus a tocar (`mnu_castle_attack_walls_simulate.py`, `mnu_castle_attack_walls_with_allies_simulate.py`) además del mission template. |
| 10 | MEDIUM | MEDIUM (sin cambio) | — |
| 11 | N/A | N/A | (research) |
| 12 | SIMPLE | **SIMPLE (más simple)** | NO tocar `auto_menu.py` (la rama ya está comentada). Solo crear el nuevo trigger. |
| 13 | SIMPLE-MEDIUM | SIMPLE-MEDIUM (sin cambio) | — |

## A5. Orden de implementación sugerido (revisado)

1. **Spec 12** — SIMPLE, sin tocar `auto_menu.py`.
2. **Spec 1** — sienta las bases.
3. **Spec 11** — ya está, no requiere implementación.
4. **Spec 5** — agregar el check en `mnu_castle_besiege.py` (player) y `process_hero_ai.py` (AI). NO tocar la lógica AI existente de `npc_decision_checklist_party_ai.py`.
5. **Spec 2** — agregar slots + detalles + **modificar `mnu_center_manage.py`** para el loop.
6. **Spec 3** — starvation cascade, setear clock en `process_hero_ai.py` (no en process_sieges).
7. **Spec 4 + 10** — player starvation trigger.
8. **Spec 7** — sanidad.
9. **Spec 8** — foraging, reusar `deliver_cattle.py` patrón. **Target: player inventory, no center food store.**
10. **Spec 6** — artillería, agregar `common_siege_attacker_refill_ammo`.
11. **Spec 9** — catapulta, agregar a mission templates + 2 menus de auto-resolve.
12. **Spec 13** — UI surface (pendiente decisión de Marlon).

## A6. Resumen ejecutivo del re-análisis

**Lo que el primer pase se perdió:**

1. **El spec 5 ya está implementado en AI con 6:1**, no 1:1 como decía el spec original.
2. **`auto_menu.py` ya tiene la rama `auto_besiege_town` comentada** — no hay que tocar el `force_wait` check.
3. **`common_siege_refill_ammo` ya existe para defensores** — la artillería puede usar el mismo patrón para attackers.
4. **`mnu_center_manage.py` itera un rango fijo de slots** — los nuevos slots FUERA de ese rango no se muestran automáticamente.
5. **`process_hero_ai.py:33-46` es donde las AI inician sieges** — faltaba en la investigación del spec 11.
6. **`slot_party_cached_strength` está stale hasta 6h** — no sirve para menu checks, hay que recalcular.
7. **El patrón de `deliver_cattle.py:38-58` se reusa para `qst_bring_food_to_siege`** — el spec 8 es más simple de lo pensado. Pero el food va al player, no al centro.
8. **`auto_menu.py:30` tiene un `force_wait` check que es independiente** del bug del auto-besiege. Debe quedarse.

**Complejidades revisadas:** spec 6 baja de COMPLEX a MEDIUM. spec 8 sigue MEDIUM pero más simple (reuso). spec 9 sube a COMPLEX+ por los 2 menus adicionales. spec 12 baja a SIMPLE (no tocar auto_menu).

**Cambios concretos al resolution.md (en este addendum):**
- Spec 2: agregar `mnu_center_manage.py` a la lista de archivos a tocar.
- Spec 3: agregar `process_hero_ai.py` (setear starvation clock).
- Spec 5: agregar `process_hero_ai.py` (check de power para AI).
- Spec 6: simplificar usando `common_siege_attacker_refill_ammo` pattern.
- Spec 8: cambiar el target del foraging de `slot_party_food_store` del centro al `trp_player` inventory.
- Spec 9: agregar `mnu_castle_attack_walls_simulate.py` y `mnu_castle_attack_walls_with_allies_simulate.py`.
- Spec 12: NO tocar `auto_menu.py`.

**Próximos pasos revisados:**

1. Marlon revisa este addendum.
2. Confirmar si la decisión de spec 5 es "no tocar la AI existente (6:1) y aplicar 1:1 solo al player".
3. Confirmar el target del foraging (player inventory vs siege supply pool).
4. Implementación 1×1 siguiendo el orden revisado de A5.
