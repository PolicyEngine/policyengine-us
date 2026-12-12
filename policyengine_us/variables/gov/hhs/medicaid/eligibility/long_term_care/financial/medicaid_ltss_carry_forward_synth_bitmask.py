from policyengine_us.model_api import *


class medicaid_ltss_carry_forward_synth_bitmask(Variable):
    value_type = int
    entity = Person
    label = "Medicaid LTSS synthesized carry-forward bitmask"
    definition_period = MONTH
    default_value = 0
    documentation = (
        "Internal Holder-backed bitmask tracking which monthly LTSS inputs "
        "were synthetically carried forward from an earlier period during "
        "multi-household preprocessing, so post-build edits, branch-local "
        "deletions, and dump/restore cycles update or undo carried rows "
        "deterministically without relying on transient simulation metadata."
    )
