from policyengine_us.model_api import *


class in_tanf_minimum_grant_eligible(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Meets Indiana TANF minimum grant conditions before prior cash test"
    definition_period = MONTH
    defined_for = "in_tanf_eligible"
    reference = (
        "https://www.in.gov/fssa/dfr/files/3400.pdf#page=42",
        "https://www.in.gov/fssa/dfr/files/3200.pdf#page=22",
    )

    def formula_2011_10_01(spm_unit, period, parameters):
        maximum = spm_unit("in_tanf_maximum_benefit", period)
        payment_income = spm_unit("in_tanf_countable_income_for_payment", period)
        enrolled = spm_unit("in_tanf_enrolled", period)
        disqualified = spm_unit("in_tanf_minimum_grant_disqualified", period)
        eligible = enrolled & ~disqualified & (payment_income >= maximum)
        if not np.any(eligible):
            return eligible

        person = spm_unit.members
        year = period.this_year
        is_caretaker = person("is_adult", year) | person("is_parent", year)
        # A parent who fails citizenship or alienage requirements can have
        # income deemed to the group without receiving assistance.
        participates = person("is_citizen_or_legal_immigrant", year)
        earnings = person("tanf_gross_earned_income", period)
        caretaker_earnings = spm_unit.sum(
            where(is_caretaker & participates, earnings, 0)
        )
        p = parameters(period).gov.states["in"].fssa.tanf
        disregard = p.income.deductions.benefit.earned_income_disregard.rate
        income_without_caretaker_earnings = payment_income - caretaker_earnings * (
            1 - disregard
        )
        return eligible & (income_without_caretaker_earnings < maximum)
