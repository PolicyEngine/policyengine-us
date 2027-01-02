from policyengine_us.model_api import max_, min_, where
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


def is_adult(spm_unit, year, parameters):
    """Whether each member is too old to be a minor child."""
    person = spm_unit.members
    p = parameters(year).gov.hhs.tanf.cash.eligibility.age_limit
    is_student = person("is_in_secondary_school", year)
    age_limit = where(is_student, p.student, p.non_student)
    return person("age", year) >= age_limit


def is_caregiver(spm_unit, year, parameters):
    """Whether each member is an adult, a parent or pregnant."""
    person = spm_unit.members
    return (
        is_adult(spm_unit, year, parameters)
        | person("is_parent", year)
        | person("is_pregnant", year)
    )


def has_member_outside_grant(spm_unit, period):
    """Whether somebody isn't in the unit, or is no citizen or qualified noncitizen.

    The model sizes the grant by everybody. So such a family keeps the regular
    SNAP calculation, and no rent subsidy counts against its MFIP cash.
    """
    status = spm_unit.members("is_citizen_or_legal_immigrant", period.this_year)
    return ~spm_unit("mn_mfip_unit_is_everybody", period) | spm_unit.any(~status)
