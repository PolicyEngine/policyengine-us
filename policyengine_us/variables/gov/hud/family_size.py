from numpy import maximum, where

from policyengine_us.tools.general import has_input_for_period


def hud_family_size(spm_unit, period):
    # Foster children and adults are occupants, not HUD family members
    # (HUD Notice PIH 2023-27, Attachment E.2). The income tables start at one person.
    family_member = ~spm_unit.members("is_in_foster_care", period)
    count = maximum(1, spm_unit.sum(family_member).astype(int))
    # Without any entries, spm_unit_size would count every occupant.
    if not has_input_for_period(spm_unit.simulation, "spm_unit_size", period):
        return count
    # In a mixed run, a blank entry reads as zero.
    size = spm_unit("spm_unit_size", period)
    return where(size > 0, size, count)
