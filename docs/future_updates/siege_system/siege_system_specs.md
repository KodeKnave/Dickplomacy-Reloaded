# Siege System — Design Specs (Brainstorm)

**Date:** 2026-09-03
**Status:** DRAFT — design notes only, not implementation
**Goal:** Replace the current vanilla-Diplomacy starvation mechanic with a richer, more realistic system that gives the player meaningful choices during long sieges on both sides (besieger and defender).

This document is a brainstorm of design ideas. None of this is implemented. It is meant to be the basis for future planning discussions.

---

## 1. Current state (for context)

The Dickplomacy siege system today is essentially vanilla Diplomacy:
- `process_sieges.py` reduces food daily; when food hits 0 there is a 10% chance per day of wounding all garrison troops.
- No player actions to influence the siege.
- No man-power check, no planning UI, no events.

The "wait until tomorrow" cancel bug is a separate issue and is already fixed on branch `fix_besiege` (commits `cd22618`, `9bf52b3`).

---

## 2. Defender side — Garrison survival model

### 2.1 Base food supply calculation

The number of days a garrison can hold out is computed from three factors:

1. **Prosperity of the center** — higher prosperity = better food base.
2. **Garrison size** — number of troops × food consumption per day. Bigger garrison = faster depletion.
3. **Center upgrades** — see section 2.2 below.

The exact formula is TBD but should make a small garrison in a prosperous town with full upgrades able to hold for ~30 days, and a large garrison in a poor castle with no upgrades last ~5-7 days.

### 2.2 New center upgrades (defender side)

Three new upgrade slots for castles and towns. Each upgrade has a construction cost, a maintenance cost, and a benefit during siege.

#### A. Armería (Armory) — better name TBD
- **Effect:** defender gains effectively unlimited projectiles (arrows, bolts, throwable ammo, gunpowder for firearms).
- **Multiplier:** triples the cap on defender projectiles.
- **Behavior:** the upgrade is **consumed after a siege resolves** (either attacker repelled or defender defeated). It must be re-acquired afterwards to restore the bonus.
- **Rationale:** represents the stockpile of pre-made ammunition being depleted during a battle.

#### B. Almacén de provisiones (Provision Storehouse)
- **Effect:** increases the number of days of food the center starts with during a siege.
- **Bonus value:** `X` days of food added to the base calculation.
- **Cost:** the owner of the center pays a **weekly maintenance cost** to keep the storehouse stocked. Food rots / is consumed even when not under siege, so the cost is permanent.
- **Reference values to tune later:** castles roughly +200 units, towns +300-400 units.
- **Open question:** should the maintenance cost be weekly denars, or should it be passive food consumption that the town has to import (link to caravan system)?

#### C. Defensas (Defenses)
- **Effect:** improves the defender's damage / bonus / advantage during the wall defense mission.
- **Implementation note:** the name for this bonus in engine is TBD. Could map to the existing `castle_exterior` / `town_walls` scene props or a new slot that multiplies defender strength.
- **Suggested bonus:** +X% to defender strength during the wall defense mission. Needs playtesting to balance.

### 2.3 Starvation cascade

When the garrison's food runs out, the consequences should escalate over time, not happen all at once:

1. **Day 0 (food = 0):** Garrison troops begin starving. Some get wounded each day (similar to current 10% / day, but maybe tied to garrison strength).
2. **Day +24h after first wound batch:** **Surrender clock** starts. If no relief or food arrives within 24h, the entire garrison is wounded and the center surrenders.

This gives the player a clear last-chance window to bring food, send a relief force, or negotiate a withdrawal.

### 2.4 Besieger side — player food starvation (player-side, not garrison)

The player is the besieger. The player has their own food store (the inventory of `p_main_party`). When the player's food store runs out:

1. **Day 0 (player food = 0):** Besieging army starts starving. Some troops get wounded each day.
2. **Day +24h:** the **siege is automatically canceled** with a message like *"Your troops are too hungry to fight! The siege has been lifted."* The player keeps the besieging army but loses the siege progress (`$g_siege_method = 0`, `$g_player_besiege_town = -1`, the slot is cleared).
3. The player can re-engage the siege later if they want, after resupplying.

This is the **player-side mirror** of the garrison surrender clock. Without it, a player who ignores the food problem can sit outside a castle indefinitely just by playing defense. The 24h clock forces a real consequence.

**Open questions:**
- Should the food clock only apply to the player, or to the garrison too (the existing 10% / day wound logic already exists in `process_sieges`)?
- If the player has a "feasting" or "eating well" mood bonus, should the clock be delayed?
- Should the message vary depending on whether the player lost troops to starvation vs. just lifted cleanly?

**Implementation note:** the player food check should run from a separate trigger, e.g. a daily `process_player_siege_food` script called from a simple trigger with interval 24h. It needs access to `p_main_party`'s food consumption, which is already implemented by the existing food system — we just need to check if the player is currently under siege.

### 2.5 Minimum besieger force (kill the 20-soldier siege exploit)

**Problem:** currently the player can start a siege with any number of troops, including absurd cases like 20 soldiers besieging a 200-garrison castle. The AI will sortie against the small force and trivially win, but if the player camps and avoids the sortie, they can still technically "besiege" for a tiny force, and the resulting assault is unwinnable except by cheesing the auto-resolve. The same problem exists for AI lords — a single lord with 30 men will be sent to siege a castle and then get slaughtered by sortie.

**Proposal:** to start or maintain a siege, the besieger must have **total party power >= garrison power**. Troop count is not the metric; **party power is**. This applies to:
- The player.
- **AI lords** (allied and enemy) — when the AI considers whether to lay siege to a center, the same threshold applies. If a lord's party power is below the garrison power, the AI should not initiate the siege at all. This avoids the "single weak lord sent to die" failure mode in vanilla.

- "Total party power" is the same metric used by `script_party_calculate_strength` or `script_party_count_fit_for_battle` with strength scaling. Need to confirm which is the right one in the codebase.
- "Garrison power" = `script_party_count_fit_for_battle` of the center, or the existing `g_enemy_fit_for_battle` / `g_friend_fit_for_battle` variables.
- **Cheat menu exception:** the existing cheat menu in the camp should still allow sieging with any force, so modders / debuggers can test without grinding troops.
- **UI feedback for the player:** if the player tries to start a siege and doesn't meet the threshold, show a message: *"You don't have enough troops to besiege this castle. You need at least N more soldiers."*
- **AI lord behavior:** the AI faction strategy in `decide_faction_ais.py` / `process_vassal_ai.py` should check the same threshold before assigning a siege order. Implementation note: this is usually a `(lt, ":power", ":garrison_power")` check added at the point where the AI decides "we should attack this center".
- **Open question:** should the threshold be strict (>=) or lenient (e.g., 80% of garrison power)? Strict matches historical reality (you need to outnumber the defender). Lenient gives a slight underdog option for roleplay.

**Why this matters:** without this check, a player with a small force can still trigger the siege flow, which leads to the unwinnable "you started a siege you cannot win" scenario. Same for lords — without the check, the AI wastes lords by sending them into unwinnable sieges. Better to refuse entry to the siege flow entirely.

---

## 3. Besieger side — Camp survival model

The besieging army is also subject to attrition. The longer the siege, the harder it gets.

### 3.1 Artillería (Artillery / ranged prep)
- **Effect:** triples the available arrows / bolts / throwable ammo / gunpowder for the siege.
- **Multiplier:** 3x for arrows/bolts, 1.5x for throwables and gunpowder (throwables and gunpowder are heavier per round).
- **Timing:** can be applied **before or after** building ladders / siege tower. Takes time to set up.
- **Time formula:** TBD (proportional to camp size? to engineer skill? to current ammo shortage?)
- **Effect in battle:** gives the besieger an archer advantage during the wall assault (more volley damage, more effective counter-archers).

### 3.2 Sanidad (Camp sanitation / health)
This is the big one for long sieges.
- **Without sanitation:** a siege can only last **2 days** before attrition starts. Each subsequent day without sanitation wounds 1/3 of the besieger's troops. By day 3, the entire besieging force is wounded.
- **With sanitation:** the attrition is mitigated or removed. Needs to be built (similar mechanic to the circunvalation in Brytenwalda).
- **Cost:** requires X men to build and Y hours of work.
- **Rationale:** without clean water, latrines, etc. disease spreads fast in pre-modern siege camps. Adds a meaningful "long siege" decision: do you invest in sanitation, or do you assault quickly?

### 3.3 Foraging — supply line mechanic
- The AI lords already have "fetch cattle" or "fetch grain" missions that show up as `qst_deliver_*` quests.
- The player does not currently have an equivalent mechanic.
- **Proposal:** let the player send an NPC (or a vassal, or the marshal) to bring cattle/grain to the siege camp. The cattle/grain is auto-consumed when near the player's main party.
- **Implementation path:** this could be a quest template (`qst_bring_food_to_siege`) issued from the siege plan menu. The NPC carries the food to the camp; on arrival, the food is added to a siege-specific food store tied to the player party.
- **Open questions:**
  - Should this food be additive to the player's inventory, or kept separate as a "siege supply pool"?
  - Should the NPC require protection (escort), or be able to make the trip alone?
  - Should the food be consumable by the player's party OR by the besieging camp's troops (if those are separate)?

---

## 4. Open design questions

These need answers before implementation starts:

1. ~~Are besieger camp troops separate from the player's party, or just the player's party itself?~~ **DECIDED: Option A** — the player IS the besieger. All besieger troops are in `p_main_party`. Sanitation and food starvation will wound `p_main_party` directly. Justification: less invasive, no save breakage, no party sync bugs, keeps existing companion / morale / autosell behavior intact. The Brytenwalda-style separate camp party (Option B) is explicitly rejected as too complex for the value it adds.
2. **How does the "24h surrender clock" interact with relief armies?** If a friendly lord arrives during the clock, does the clock reset? Does the garrison regain some food? **DECIDED:** The 24h surrender clock is per-party, not per-center. Each besieging force (the player OR an allied lord) has its own food store and its own clock. When a friendly lord arrives to "relieve" the siege, the situation becomes:
   - The original besieger (player) withdraws from the siege, their clock is paused/cancelled.
   - The relieving lord becomes the new besieger and starts a fresh 24h clock with their own food store.
   - Lords suffer starvation the same way the player does (their party inventory is the food store). Need to verify how the engine exposes this — lords in Warband have a `p_main_party` analogue (`p_temp_party` or attached to their leader's party) and the same food consumption logic should apply.
   - If the garrison surrenders to the relieving lord, the lord takes the center. The player does not get the fief unless they're the marshal and the lord is their vassal.
   - **Action item:** investigate `script_party_count_members_with_full_health` and `script_center_get_food_consumption` to see if they work for AI lord parties or only `p_main_party`. The current `process_sieges` script in the source uses `p_collective_enemy` / `p_collective_friends` for some logic — that may already work for AI lords.
3. ~~Are the new upgrades persistent across sieges, or do they need to be re-built each time?~~ **DECIDED** — all three upgrades are **permanent structures** once built. The difference is in whether they actively provide the bonus:
   - **Armería:** **consumed on use** (single-use per siege battle). Once the siege resolves (defender repels OR attacker wins), the armería is consumed and must be re-acquired before the next siege. Slot resets to 0. This is the only one that's NOT permanent in effect.
   - **Almacén de provisiones:** **permanent structure, conditional bonus**. The upgrade itself is built once and stays forever. The bonus (extra food days during siege) is only active while the owner has enough denars to pay the weekly maintenance. If the owner can't pay, the upgrade is still there but the bonus is paused — it comes back when the owner can pay again. No re-construction needed.
   - **Defensas:** **permanent, always-active**. Built once, bonus always applies during any siege. No maintenance cost, no conditional. Simplest of the three.
   - Rationale: this matches the user's mental model — you build something once and it stays; the only question is whether the bonus is active right now. The armería is the exception because it represents a physical stockpile of ammunition that gets used up.
4. ~~What UI surface exposes the siege plan menu?~~ **PENDING REDESIGN** — the user will redesign this later. Three options were originally on the table: a new sub-menu in `mnu_castle_besiege`, a presentation (overlay), or a dialog with the player. Do not commit to any approach yet.
5. **How does this interact with the `script_game_event_simulate_battle` flow?** When a relief force meets the besieger in the field, the current code calls `script_lift_siege`. We need to make sure the new food/upgrade state is preserved or reset correctly in that path. **NEEDS INVESTIGATION:**
   - Trace the call chain: when a relief force meets the besieger in the field, does the engine always call `script_lift_siege`, or are there other paths that end a siege?
   - Confirm that all the new state variables we plan to introduce (e.g. `$g_player_siege_food_clock`, `$g_center_armeria_active`, `$g_center_almacen_active`, etc.) are reset/preserved consistently across these paths.
   - Test what happens if a player wins the field battle against the relief force — does the siege resume normally, or does the engine leave it in a weird state?
   - The armería being "consumed" in a battle needs to fire whether the battle is the assault (in the script flow) or a relief-encounter (which goes through a different path). Verify both paths trigger the consumption.

### 5.1 New: attacker-side upgrades (parallel to defender upgrades)

Following the same design pattern as defender upgrades (Armería, Almacén, Defensas), the attacker can build offensive counterparts during the siege:

- **Catapultas (Siege Engines / Artillery Preparation):**
  - Counterpart to the defender's Armería. The defender boosts defender projectiles; the attacker boosts attacker ranged damage during the wall assault.
  - **Time to build:** 3 days. Significantly longer than ladders/siege tower to make it a strategic choice.
  - **Visual:** open question — adding a real catapult to the castle_exterior scene may not be feasible without new assets. Fallback options:
    - No visual change; the bonus is invisible and shown in the post-battle stats.
    - A particle-system effect (dust clouds, banners) that suggests preparation work.
    - A model prop in the camp scene (siege camp) instead of the castle scene.
  - **Effect in battle:** +X% to attacker archer / ranged damage during the wall assault mission. Tunable value TBD.
  - **Single-use per siege battle** (same logic as defender Armería — consumed after the battle).
  - This is the attacker's "artillery" option that pairs with the new "Artillería" effect from section 3.1 (the ranged ammo multiplier). They could be the same system, or separate. Open question.

**Open question:** should the catapult upgrade be **mandatory before starting the assault** (if you have it, you can use it), or **optional** (you can choose to build it or not, then assault)? Recommendation: optional, gives player choice.

**Why this matters:** without an attacker-side upgrade that mirrors the defender's Armería, the defender has an asymmetric advantage. If a defender invests in Armería, the attacker needs an equivalent investment to counter it.

---

## 5. Auto-siege-progress trigger (Lily's script)

**Context:** the `auto_besiege_progress.py` simple trigger added by LilyModzStuff was the cause of the "wait until tomorrow" cancel bug. The branch `fix_besiege` currently has 3 patches that mask the bug:

1. `wait_24_hours` flag `5` → `0` (so the engine doesn't wake the player for encounters)
2. `auto_besiege_progress.py` check `(eq, "$g_siege_force_wait", 0)` to skip the trigger during a player-initiated wait
3. `auto_menu.py` same `force_wait` check

### Open questions about this trigger

- **What was Lily's intent?** The trigger does three things (see source):
  - **Distance check:** if the player is more than `raid_distance/2` units from the besieged center, lift the siege. (Original vanilla behavior.)
  - **Warning:** if the player is between `raid_distance/3` and `raid_distance/2`, show a warning. (Original vanilla behavior.)
  - **Auto-start encounter:** if the siege is ready (ladders/tower built) and the method-finish time has passed and it's not night, auto-trigger the assault encounter. (Original vanilla behavior.)
- **Why was it removed from BeggarsDiplomacy / Diplomacy source?** Because vanilla Diplomacy only has the first two checks (in a different trigger, `auto_besiege_renown`). Brytenwalda has the full version with all three. Lily likely copied it from Brytenwalda.

### Should we keep it or remove it?

| Option | Pros | Cons |
|--------|------|------|
| **Keep it as-is + 3 patches** | Less risk of breaking other features | Still fragile, depends on `force_wait` being respected everywhere |
| **Keep only the distance check** (remove auto-start) | Fixes the bug, keeps the distance warning | Player has to manually click "assault" — small UX change |
| **Remove entirely** | Simplest, no risk of future similar bugs | Player loses the "you're too far from the siege" warning |
| **Replace with a new dedicated trigger that only does distance** | Cleanest, easiest to maintain | Requires renaming / restructuring |

**Recommendation:** replace the trigger with a dedicated distance-only check. The auto-start behavior is convenient but not essential, and removing it is the most robust fix. The 3 patches on `fix_besiege` would then become unnecessary and can be reverted.

**This needs investigation:** we need to confirm that the auto-start behavior is not relied on by any other feature in Dickplomacy (e.g., story quests, scripted events).

---

## 6. Implementation order (proposed)

If/when we decide to implement this, suggested order is:

1. **Investigate `auto_besiege_progress` and decide whether to remove it.** Test if any feature breaks.
2. **Add the new center upgrades (Armería, Almacén, Defensas)** as new slots in the center upgrade system. Wire them into the relevant mission templates.
3. **Modify `process_sieges` to use the new food calculation** based on prosperity, garrison size, and upgrades. Implement the 24h surrender clock.
4. **Add the new siege plan menu** with options to start sanitation, send foraging, request artillery. Wire to the existing `mnu_castle_besiege` flow.
5. **Add the foraging quest template** that issues a `qst_bring_food_to_siege` from the siege plan menu.
6. **Balance pass** — playtest and tune all the multipliers and thresholds.

Each step is its own commit, with backups and compile between.

---

## 7. Reference mods surveyed

See `overview.md` in this same directory for the full survey of Brytenwalda, BeggarsDiplomacy, Diplomacy 4.litdum, and TweakMB. The Brytenwalda siege warfare system (port by "chief") is the closest existing implementation and is the recommended starting point for ports.
