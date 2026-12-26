from policyengine_us.model_api import max_, min_
from policyengine_us.variables.gov.states.mn.dcyf.mfip.income._child_support_paid import (
    deduct_child_support_paid,
)


def mfip_grant(spm_unit, period, parameters):
    """The monthly MFIP grant, cash and food together.

    Minn. Stat. 142G.16, subd. 2, takes countable income off the family wage level
    and the full transitional standard, which holds both portions.
    """
    full_ts = spm_unit("mn_mfip_full_transitional_standard", period)
    family_wage_level = spm_unit("mn_mfip_family_wage_level", period)
    countable_earned = spm_unit("mn_mfip_countable_earned_income", period)
    countable_unearned = spm_unit("mn_mfip_countable_unearned_income", period)
    countable_earned, countable_unearned = deduct_child_support_paid(
        spm_unit, period, parameters, countable_earned, countable_unearned
    )
    # Step 1: Subtract countable earned from FWL, floor at 0
    fwl_minus_earned = max_(family_wage_level - countable_earned, 0)
    # Step 2: Cap at full transitional standard
    earned_based_benefit = min_(fwl_minus_earned, full_ts)
    # Step 3: Subtract countable unearned income, floor at 0
    after_unearned = max_(earned_based_benefit - countable_unearned, 0)
    # Cap at full TS (guards against negative unearned inflating benefit)
    return min_(after_unearned, full_ts)


def has_member_outside_grant(spm_unit, period):
    """Whether a member gets SSI or is neither a citizen nor a qualified noncitizen.

    MFIP leaves SSI recipients and undocumented members out of the grant, and the
    model sizes the grant by everybody, so such a family keeps regular SNAP.
    """
    person = spm_unit.members
    return spm_unit.any(
        (person("ssi", period) > 0)
        | ~person("is_citizen_or_legal_immigrant", period.this_year)
    )
