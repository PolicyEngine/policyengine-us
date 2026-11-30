from policyengine_us.model_api import *


class in_tanf(Variable):
    value_type = float
    entity = SPMUnit
    label = "Indiana Temporary Assistance for Needy Families (TANF)"
    unit = USD
    definition_period = MONTH
    reference = (
        "https://iga.in.gov/laws/2025/ic/titles/12/#12-14-2-5",
        "https://iar.iga.in.gov/code/2026/470/10.3#470-10.3-4-4",
        "https://www.in.gov/fssa/dfr/files/3400.pdf#page=42",
    )
    defined_for = "in_tanf_eligible"

    def formula(spm_unit, period, parameters):
        maximum_benefit = spm_unit("in_tanf_maximum_benefit", period)
        countable_income = spm_unit("in_tanf_countable_income_for_payment", period)
        benefit = max_(maximum_benefit - countable_income, 0)
        # Cap at the maximum benefit so negative countable income cannot
        # inflate the grant above the maximum.
        return min_(benefit, maximum_benefit)

    def formula_2011_10_01(spm_unit, period, parameters):
        p = parameters(period).gov.states["in"].fssa.tanf
        maximum_benefit = spm_unit("in_tanf_maximum_benefit", period)
        payment_income = spm_unit("in_tanf_countable_income_for_payment", period)
        regular_grant = in_tanf.formula(spm_unit, period, parameters)

        person = spm_unit.members
        # Adults and parents in the unit represent participating caretakers.
        is_caretaker = person("is_adult", period.this_year) | person(
            "is_parent", period.this_year
        )
        earnings = person("tanf_gross_earned_income", period)
        caretaker_earnings = spm_unit.sum(where(is_caretaker, earnings, 0))
        disregard = p.income.deductions.benefit.earned_income_disregard.rate
        payment_without_caretaker_earnings = payment_income - caretaker_earnings * (
            1 - disregard
        )

        enrolled = spm_unit("is_tanf_enrolled", period)
        received_last_month = spm_unit("receives_tanf", period.last_month)
        disqualified = spm_unit("in_tanf_minimum_grant_disqualified", period)
        eligible_for_minimum = (
            enrolled
            & received_last_month
            & ~disqualified
            & (payment_income >= maximum_benefit)
            & (payment_without_caretaker_earnings < maximum_benefit)
        )
        return where(
            eligible_for_minimum, p.amount_of_assistance.minimum_grant, regular_grant
        )
