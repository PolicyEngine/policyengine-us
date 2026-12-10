from policyengine_us.model_api import *


class il_tanf_countable_earned_income_for_grant_calculation(Variable):
    value_type = float
    entity = SPMUnit
    label = "Illinois Temporary Assistance for Needy Families (TANF) countable earned income for grant calculation"
    unit = USD
    definition_period = MONTH
    reference = (
        "https://www.dhs.state.il.us/page.aspx?item=19815",  # WAG 25-06-03-a
        "https://www.dhs.state.il.us/page.aspx?item=15232",  # PM 08-01-02-c
        "https://www.dhs.state.il.us/page.aspx?item=15234",  # PM 08-01-02-d
        "https://www.dhs.state.il.us/page.aspx?item=15865",  # WAG 10-02-02-c
        "https://www.dhs.state.il.us/page.aspx?item=15882",  # PM 10-04-01
    )
    defined_for = StateCode.IL

    def formula(spm_unit, period, parameters):
        rate = parameters(period).gov.states.il.dhs.tanf.income.disregard.rate
        gross_earnings = spm_unit("il_tanf_countable_gross_earned_income", period)
        disregard = rate * max_(gross_earnings, 0)
        care_disregard = spm_unit("il_tanf_childcare_deduction", period)
        return max_(gross_earnings - disregard - care_disregard, 0)

    def formula_2010_07_01(spm_unit, period, parameters):
        rate = parameters(period).gov.states.il.dhs.tanf.income.disregard.rate
        gross_earnings = spm_unit("il_tanf_countable_gross_earned_income", period)
        person = spm_unit.members
        head_or_spouse = person("is_tax_unit_head_or_spouse", period)
        eligible_parent = person("il_tanf_payment_eligible_parent", period)
        person_earnings = person("il_tanf_gross_earned_income", period)
        disregard = spm_unit.sum(
            where(
                eligible_parent & head_or_spouse,
                np.floor(rate * max_(person_earnings, 0)),
                0,
            )
        )
        reported_gross = spm_unit.sum(head_or_spouse * person_earnings)
        excluded_gross = spm_unit.sum(
            (head_or_spouse & ~eligible_parent) * person_earnings
        )
        # A unit-level earnings input can omit or override the worker amounts.
        disregard = where(
            gross_earnings == reported_gross.astype(gross_earnings.dtype),
            disregard,
            rate * max_(gross_earnings - excluded_gross, 0),
        )
        care_disregard = spm_unit("il_tanf_childcare_deduction", period)
        return max_(gross_earnings - disregard - care_disregard, 0)
