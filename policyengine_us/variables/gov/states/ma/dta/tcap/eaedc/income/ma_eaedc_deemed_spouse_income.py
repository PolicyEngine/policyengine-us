from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.ma.dta.tcap.eaedc._assistance_unit import (
    eaedc_unearned_income,
    receives_ssi_or_supplement,
    spouse_in_unit,
)


class ma_eaedc_deemed_spouse_income(Variable):
    value_type = float
    entity = Person
    label = "Income a spouse deems to a Massachusetts EAEDC applicant"
    unit = USD
    definition_period = MONTH
    defined_for = StateCode.MA
    documentation = (
        "The income that this person's spouse in the home would deem to them. "
        "It counts only when this person applies for EAEDC and the spouse "
        "does not. The income of a spouse who gets SSI or the State Supplement "
        "is noncountable, so nothing is deemed."
    )
    reference = (
        "https://www.law.cornell.edu/regulations/massachusetts/106-CMR-704-335",
        "https://www.law.cornell.edu/regulations/massachusetts/106-CMR-704-250",  # (A)(1), (A)(2)
        "https://www.mass.gov/doc/chapter-704-financial-eligibility/download#page=56",
        "https://eohhs.ehs.state.ma.us/DTA/PolicyOnline/BEACON5/%21SSL%21/WebHelp/EAEDC/Financial_Req/Inc_Deemed.htm",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.states.ma.dta.tcap.eaedc.standard_assistance.amount
        gross_earnings = person("ma_tcap_gross_earned_income", period)
        work_expenses = person("ma_tafdc_work_related_expense_deduction", period)
        unearned = eaedc_unearned_income(person, period, parameters, in_unit=False)
        already_counted = person(
            "ma_eaedc_income_counted_for_dta_cash_assistance", period
        )
        income = max_(gross_earnings - work_expenses, 0) + unearned
        # 704.335(B)(1) deems income "Excluding the types of noncountable income
        # as provided in 106 CMR 704.250".
        noncountable = person(
            "ma_eaedc_only_dta_cash_assistance", period
        ) | receives_ssi_or_supplement(person, period)
        deemable = where(
            noncountable,
            0,
            max_(income - max_(already_counted, 0) - p.base.H, 0),
        )
        spouse = spouse_in_unit(person, period)
        return where(spouse >= 0, deemable[max_(spouse, 0)], 0)
