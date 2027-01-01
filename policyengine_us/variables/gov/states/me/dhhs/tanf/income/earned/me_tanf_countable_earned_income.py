from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.de.dss.poc.de_poc_countable_income import (
    reported,
)
from policyengine_us.variables.gov.states.me.dhhs.tanf.income.deductions.me_tanf_dependent_allocation import (
    dependent_allocation,
    support_paid,
)
from policyengine_us.variables.gov.states.me.dhhs.tanf.me_tanf_is_assistance_unit_member import (
    counts_income,
)


class me_tanf_countable_earned_income(Variable):
    value_type = float
    entity = SPMUnit
    label = "Maine TANF countable earned income"
    unit = USD
    definition_period = MONTH
    reference = (
        "https://legislature.maine.gov/statutes/22/title22sec3762.pdf#page=4",
        "https://www1.maine.gov/dhhs/sites/maine.gov.dhhs/files/rule-2024-10/TANF%20120A%20Rule%20Pages%20%28TC%29.pdf#page=4",
    )
    defined_for = StateCode.ME

    def formula(spm_unit, period, parameters):
        return _income_after_ordinary_disregard(spm_unit, period, parameters)

    def formula_2019_10_01(spm_unit, period, parameters):
        unearned_part = dependent_allocation(spm_unit, period, parameters)
        # The stored me_tanf_dependent_allocation is a float32, and its noise
        # could cost a dollar. Keep double precision unless it was entered.
        earned = spm_unit.members(
            "me_tanf_earned_income_after_disregard_person", period
        )
        allocation = where(
            reported(spm_unit, "me_tanf_dependent_allocation", period),
            spm_unit("me_tanf_dependent_allocation", period),
            dependent_allocation(spm_unit, period, parameters, earned),
        )
        ordinary_income = _income_after_ordinary_disregard(
            spm_unit, period, parameters, allocation - unearned_part
        )
        disregard = spm_unit.members("me_tanf_step_earnings_disregard", period)
        return _compare_step_income(
            spm_unit, period, parameters, unearned_part, ordinary_income, disregard
        )


def _compare_step_income(
    spm_unit, period, parameters, unearned_part, ordinary_income, disregard
):
    if not np.any(disregard > 0):
        return ordinary_income

    gross_income = spm_unit.members("me_tanf_gross_earned_income", period)
    ordinary_person_income = spm_unit.members(
        "me_tanf_earned_income_after_disregard_person", period
    )
    step_person_income = where(
        disregard > 0,
        min_(ordinary_person_income, max_(gross_income - disregard, 0)),
        ordinary_person_income,
    )
    care_deduction = spm_unit("me_tanf_child_care_deduction", period)
    step_allocation = dependent_allocation(
        spm_unit, period, parameters, step_person_income
    )
    step_income = max_(
        _after_support(spm_unit, period, parameters, step_person_income)
        - (step_allocation - unearned_part)
        - care_deduction,
        0,
    )
    unearned_income = spm_unit("me_tanf_countable_unearned_income", period)
    standard = spm_unit("me_tanf_standard_of_need", period)
    maximum = spm_unit("me_tanf_maximum_benefit", period)

    def grant(earnings):
        return min_(max_(standard - earnings - unearned_income, 0), maximum)

    use_step = spm_unit.any(disregard > 0) & (
        grant(step_income) > grant(ordinary_income)
    )

    # Section 3762(3)(B)(6) also excludes the applied Step disregard
    # from the income used for the housing allowance.
    return where(use_step, step_income, ordinary_income)


def _after_support(spm_unit, period, parameters, earned):
    person = spm_unit.members
    paid = support_paid(person, period, parameters)
    if np.any(paid > 0):
        # IV B(4)(b). Use only the balance left after the payer's unearned income.
        unearned = person("me_tanf_unearned_income_person", period)
        earned = max_(earned - max_(paid - unearned, 0), 0)
    return spm_unit.sum(earned * counts_income(person, period))


def _income_after_ordinary_disregard(spm_unit, period, parameters, allocation=0):
    # Per 22 M.R.S. Section 3762(3)(B)(7-D):
    # Each employed person gets $108 flat + 50% disregard (applied per person)
    # Then child care deduction applies at household level
    person = spm_unit.members
    earned_after_disregard = _after_support(
        spm_unit,
        period,
        parameters,
        person("me_tanf_earned_income_after_disregard_person", period),
    )

    # Subtract child care deduction (work-related expense)
    child_care_deduction = spm_unit("me_tanf_child_care_deduction", period)

    return max_(earned_after_disregard - allocation - child_care_deduction, 0)
