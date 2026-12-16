from policyengine_us.model_api import max_, min_, where


def mfip_budget_members(person, period):
    family = person("mn_mfip_family_member", period)
    # The standalone income calculations also support hypothetical units.
    receives_other_assistance = (person("ssi", period) > 0) | (
        person("mn_msa_person", period) > 0
    )
    return (family & ~receives_other_assistance) | ~person.spm_unit.any(family)


def deduct_mfip_income(
    spm_unit, period, parameters, countable_earned, countable_unearned
):
    person = spm_unit.members
    support = max_(person("child_support_expense", period), 0) + max_(
        person("alimony_expense", period), 0
    )
    allocation = max_(person("mn_mfip_allocated_unmet_need", period), 0)
    allocation *= person("age", period.this_year) >= 18
    budget_member = mfip_budget_members(person, period)
    deductions = (support + allocation) * budget_member

    # Attribute the unit's counted earnings to earners in proportion to
    # earnings above their individual flat disregards.
    p = parameters(period).gov.states.mn.dcyf.mfip.income.earned_income_disregard
    earnings = person("tanf_gross_earned_income", period)
    earnings = max_(earnings - p.flat_amount, 0) * budget_member
    total_earnings = person.spm_unit.sum(earnings)
    earned_share = earnings / where(total_earnings > 0, total_earnings, 1)
    own_earned = spm_unit.project(countable_earned) * earned_share

    # Attribute the child support income exclusion to recipients.
    support_received = max_(person("child_support_received", period), 0)
    support_received *= budget_member
    total_support = person.spm_unit.sum(support_received)
    support_share = support_received / where(total_support > 0, total_support, 1)
    support_exclusion = person.spm_unit(
        "mn_mfip_child_support_income_exclusion", period
    )
    own_unearned = max_(
        person("mn_mfip_gross_unearned_income", period)
        - person("mn_mfip_rsdi_income_exclusion", period)
        - support_exclusion * support_share,
        0,
    )
    from_earned = min_(deductions, max_(own_earned, 0))
    from_unearned = min_(deductions - from_earned, own_unearned)
    return (
        countable_earned - spm_unit.sum(from_earned),
        countable_unearned
        - min_(spm_unit.sum(from_unearned), max_(countable_unearned, 0)),
    )
