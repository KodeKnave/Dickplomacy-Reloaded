# -*- coding: cp1254 -*-
from header_common import *
from header_operations import *
from header_parties import *
from header_items import *
from header_skills import *
from header_triggers import *
from header_troops import *
from header_music import *
from header_terrain_types import *
from module_factions import dplmc_factions_end

from module_constants import *

from compiler import *

## spec 12: split auto_besiege_progress into two clean responsibilities.
## This trigger handles ONLY the distance check + warning. The auto-start
## encounter (when method is ready) is no longer here -- the player clicks
## 'assault' manually from mnu_castle_besiege.py. No force_wait check needed
## because there's no longer an auto-start that could conflict with the
## player's rest_for_hours_interactive wait.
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
