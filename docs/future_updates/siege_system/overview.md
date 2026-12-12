# Siege System — Research Overview of Mod Alternatives

**Date:** 2026-09-03
**Purpose:** Survey of siege-related features available in established Warband mods (Brytenwalda, BeggarsDiplomacy, Diplomacy 4.litdum, TweakMB) so we can decide what to port into Dickplomacy Reloaded. This is research only — no code is being ported yet.

**Status of Dickplomacy today (2026-09-03):** Vanilla Diplomacy siege system inherited from the Diplomacy 4.x source. Has a wait_24_hours option in `mnu_castle_besiege.py` and a 10%-chance wound mechanic on starved centers in `process_sieges.py`. The `auto_besiege_progress.py` trigger added by LilyModzStuff has been causing "wait till tomorrow" to be interrupted (fixed on branch `fix_besiege` with commits `cd22618` + `9bf52b3`).

---

## Mods surveyed

| Mod | Source | Style | Siege system depth |
|-----|--------|-------|--------------------|
| **Brytenwalda** (gdwitt fork) | https://github.com/gdwitt/Brytenwalda | Standalone, Dark Ages theme | **Most detailed — full siege warfare planning UI** |
| **BeggarsDiplomacy** | https://github.com/WuphonsReach/BeggarsDiplomacy | Diplomacy 4.3 fork + extras | Clean Diplomacy baseline, no siege overhaul |
| **Diplomacy 4.litdum** | https://www.nexusmods.com/mbwarband/mods/6120 | Total overhaul, no source | Mentions "New Sieges & Siege AI" in features |
| **TweakMB** | https://www.nexusmods.com/mbwarband/mods/1751 | Native tweak | Has "Whether you can be attacked while resting" toggle |

---

## 1. Brytenwalda — Siege Warfare System ("chief" port)

The most detailed and interesting system. Originally ported by "chief" into Brytenwalda. Adds a dedicated planning UI accessed from the castle_besiege menu.

### Global variables used

- `$g_siege_realism` (0/1) — master switch (siege realism on/off)
- `$g_siege_circunvalation` (0/1/2) — build fence/blockade around settlement (0 = none, 1 = in progress, 2 = done)
- `$g_close_port` (0/1/2) — block coastal port (towns only)
- `$g_traicion_interna` (0/1/2/3) — internal traitor spy mission
- `$g_campos_cercanos` (0/1/2) — loot and burn nearby crops
- `$g_infiltracion_interna` (0/1/2/3) — infiltrate men to damage defenses
- `$g_siege_saneamiento` (0/1) — build latrines/wells at siege camp
- `$g_siegewarfare_metodo` — timestamp for the last action (used as a "is action done?" check)
- `$g_empieza_asedio` — flag for entering siege plan menu

### Menu: `mnu_siege_plan`

A new menu added to the castle_besiege flow, with a dedicated background mesh `mesh_siegeplan`. Shows the current state of each siege action via `str_*` strings (s15 = circunvalation, s16 = port, s17 = traitor, s18 = crops, s19 = infiltration, s20 = sanitation).

### Options (with their man-power and prerequisite requirements)

| Option | Men required | Prerequisite | Effect |
|--------|--------------|--------------|--------|
| `town_investigar` | 10+ | center is not player's own | Infiltrate yourself to investigate defenses. Random chance: `(player_alarm + num_men*3/8)` |
| `traicion_interna` | 10+ | circunvalation = 2 | Start internal traitor spy mission |
| `traicion_interna3` | — | `g_traicion_interna = 1`, `cur_hours >= g_siegewarfare_metodo` | Check outcome (random 0-4 → 5 result menus) |
| `build_circunvalation` | 200+ | `g_siege_circunvalation = 0` | Start building blockade |
| `close_circunvalation` | — | `g_siege_circunvalation = 1`, time elapsed | Finish blockade: `change_center_prosperity -3`, set `slot_center_blockaded = 1` |
| `infiltracion_interna` | 20+ | circunvalation = 2 | Start infiltration |
| `infiltracion_interna3` | — | `g_infiltracion_interna = 1`, time elapsed | Check outcome (random 0-4) |
| `closed_port` | 150+ | `slot_town_port = 1`, `g_close_port = 0` | Start blocking port |
| `closed_port2` | — | `g_close_port = 1`, time elapsed | Port battle result (random 0-7 → 8 outcomes) |
| `closed_port3` | — | `g_close_port = 2` | Coastal assault from sea |
| `build_varios` | 50+ | `g_siege_saneamiento = 0` | Build sanitation (latrines/wells) |
| `destruir_campos_a` | 50+ | `g_campos_cercanos = 0` | Loot nearby crops (uses the same `rest_for_hours_interactive` 5,1 wait mechanic) |
| `destruir_campos_b` | — | `g_campos_cercanos = 1` | Check crops status (seasonal) |

### Trigger in `module_simple_triggers.py` (lines 161-195)

```python
(0.25,
   [
      (gt,"$auto_besiege_town",0),
      (gt,"$g_player_besiege_town", 0),
      (ge, "$g_siege_method", 1),
      (store_distance_to_party_from_party, ":distance", "$g_player_besiege_town", "p_main_party"),
      (try_begin),
        (gt, ":distance", raid_distance / 2),
        (str_store_party_name_link, s1, "$g_player_besiege_town"),
        (display_message, "@You have broken off your siege of {s1}."),
        (call_script, "script_lift_siege", "$g_player_besiege_town", 0),
        (assign, "$g_player_besiege_town", -1),
        (assign, "$g_raid_distance_warned", 0),
      (else_try),
        (ge, ":distance", raid_distance / 3),
        (neq, "$g_raid_distance_warned", 1),
        (str_store_party_name_link, s1, "$g_player_besiege_town"),
        (display_message, "@You cannot maintain your siege of {s1} from this distance. You risk your lines breaking."),
        (assign, "$g_raid_distance_warned", 1),
      (else_try),
        (assign, "$g_raid_distance_warned", 0),
        (store_current_hours, ":cur_hours"),
      (eq, "$g_siege_force_wait", 0), #chief cambia para reparar bug de esperar
      (ge, ":cur_hours", "$g_siege_method_finish_hours"),
      (ge, ":cur_hours", "$g_siegewarfare_metodo"),
        (neg|is_currently_night),
        (rest_for_hours, 0, 0, 0), #stop resting, if resting
        (start_encounter, "$auto_besiege_town"),
      (try_end),
   ]),
```

**Important note:** the comment `#chief cambia para reparar bug de esperar` next to the `force_wait` check confirms this is exactly the same bug we just fixed in Dickplomacy. Brytenwalda has the same trigger and same fix.

### Effect on starvation

Setting `slot_center_blockaded = 1` after circunvalation completion is the lever that should be checked in `process_sieges.py` to multiply the food consumption rate of the center. Brytenwalda's `process_sieges` does not appear to be modified for this in the source we have, so the actual food-rate multiplier is likely done in another script or via slot checks in `script_center_get_food_consumption`.

### What the result menus do

Each action has 4-8 result variants. For example, `traicion_interna3` jumps to one of 5 menus (`mnu_traicion_resultado1` ... `mnu_traicion_resultado5`), each with different consequences. This is essentially a mini-event system.

### Portability assessment

- **Code volume:** ~500-700 lines of Python (menus + strings + globals + trigger tweaks)
- **Compatibility:** Brytenwalda is `Warband Module System 1.157` era. Dickplomacy uses 1.166+ (WSE2). The opcode set is mostly compatible but some headers may need adjustment.
- **Risk:** Medium. The system is self-contained but touches `process_sieges` for starvation coupling. Need to verify the slot-based food consumption chain before porting.
- **Effort:** 1-2 sessions minimum if doing the full port. Less if cherry-picking just 1-2 options.

---

## 2. BeggarsDiplomacy

- Source: https://github.com/WuphonsReach/BeggarsDiplomacy
- **Has the same `wait_24_hours` flag pattern as Dickplomacy** (`rest_for_hours_interactive, ..., 5, 1`)
- **Has the same `force_wait=0` check in `auto_besiege_renown`** (commit-inherited from Diplomacy source)
- **Does NOT have `auto_besiege_progress.py`** — this is the trigger that was causing the wait cancel bug in Dickplomacy
- The `process_sieges` script is **identical** to Dickplomacy's (10% wounds on starved centers)
- No new siege events, no planning UI

**Takeaway:** BeggarsDiplomacy is a useful reference for "what the Diplomacy baseline looks like" but does not provide new siege features to port.

---

## 3. Diplomacy 4.litdum

- Source: **not publicly available** (only compiled binaries on Nexus/Steam Workshop)
- Mentions "New Sieges & Siege AI" in its feature list: "attacker archers decide whether to stand and fire or attack walls based on defender strength/position; defender archers are more effective; new siege tower; defender archers use flaming arrows"
- All these are **battle-time** AI improvements, not **siege planning** improvements
- Without source we cannot port specifics, only borrow the design ideas

**Takeaway:** Useful for design inspiration (e.g., "archers that choose ground vs wall" AI) but we cannot directly copy code.

---

## 4. TweakMB

- Source: https://www.nexusmods.com/mbwarband/mods/1751
- Native-only tweak. Has a config option: **"Whether you can be attacked while resting"**
- This is the exact flag we hard-coded by changing `5` to `0` in the `wait_24_hours` of `mnu_castle_besiege.py` (commit `cd22618`)

**Takeaway:** Confirms the approach we took. If we wanted to expose this as a player-facing config option (in the camp menu), we would need to plumb the choice through a global variable and the `rest_for_hours_interactive` call.

---

## Summary — what to consider porting to Dickplomacy

### Tier 1: Easy wins, high value

1. **Faster starvation** — In `source/scripts/process_sieges.py`, change the 10% wound chance to 30% or 50%. Single-line change. Makes starve-out viable in 5-10 days instead of 30+. Very low risk.

2. **Configurable "attackable while waiting"** — Add a player-facing checkbox in the camp menu (or in the siege menu) that controls whether `rest_for_hours_interactive` uses flag 0 or 5. Exposes what we just hard-coded. Medium effort.

### Tier 2: Brytenwalda-style siege planning UI

3. **Circunvalation (blockade)** — Build fence around settlement, requires 200+ men, completes in X hours, sets `slot_center_blockaded = 1`. Self-contained. Most directly port-able of the Brytenwalda options.

4. **Burn nearby crops** — Loot and burn surrounding villages' crops, requires 50+ men. The `destruir_campos_a` action already uses the same `rest_for_hours_interactive` mechanic as the wait, so easy integration. Result is season-dependent (spring/summer vs autumn).

### Tier 3: Advanced (Brytenwalda full port)

5. **Internal traitor / Infiltration** — Spies attempt to find traitors or sabotage defenses. 5 outcome variants. ~150 lines including result menus.

6. **Block coastal port + coastal assault** — Only works on towns with `slot_town_port = 1`. 8 outcome variants. ~150 lines.

7. **Sanitation system** — Player camp disease prevention. Requires 50+ men to build. ~50 lines.

8. **Siege realism master switch** — `$g_siege_realism` toggles the entire UI on/off, so players who don't want the complexity can opt out. Cheap to add.

### Not recommended for port

- Diplado diplomacy-plus-for-warband is a Diplomacy 4.3 fork and doesn't have unique siege features.
- AD1257 has a 7-day-supply system but is a total conversion mod (Age of Dark Kings setting), so porting its siege is invasive.
- TweakMB's only siege-related option is the "attackable while resting" toggle, which we already have.

---

## File index (for actual port work)

| Concept | Brytenwalda source location |
|---------|-----------------------------|
| Siege plan menu | `module_game_menus.py:10889-12460` |
| Wait + force_wait fix | `module_simple_triggers.py:161-206` |
| Process sieges | `module_scripts.py` (search for `"process_sieges"`) |
| Strings | `module_strings.py` (search for `siege_realism`, `circunvalation`, `saneamiento`, `campos_cercanos`, `infiltracion_interna`, `traicion_interna`, `puerto`) |
| Globals | `module_variables.py` |

---

## Open questions to decide before porting

1. **Do we want the full planning UI or just 1-2 of the actions?** (full port is ~500-700 LOC, single action is ~50-100)
2. **Should the system be opt-in via `$g_siege_realism` flag or always-on?**
3. **Do we couple to the existing starvation system (multiply food consumption when `slot_center_blockaded = 1`)?** This requires changes to `script_center_get_food_consumption`.
4. **What man-power thresholds make sense for Dickplomacy's balance?** Brytenwalda uses 200/150/50 men. Our troops are different.
