from policyengine_us.model_api import *
from policyengine_us.variables.gov.ssa.ssi.eligibility.resources.deemed._ssi_spouses import (
    _ssi_spouse_index,
)
from policyengine_us.variables.gov.states.ma.dta.tcap.eaedc.income.ma_eaedc_caregiver_case_countable_income import (
    eaedc_excludes_all_income,
    eaedc_individual_unearned_income,
)


class ma_eaedc_spousal_deemed_income(Variable):
    value_type = float
    entity = Person
    label = "Income deemed from a co-resident spouse to a Massachusetts EAEDC applicant"
    documentation = (
        "The formula applies to a spouse outside EAEDC and TAFDC. Supply "
        "zero if the spouse is an applicant or client of either program."
    )
    unit = USD
    definition_period = MONTH
    defined_for = StateCode.MA
    reference = "https://www.mass.gov/doc/106-cmr-704-transitional-cash-assistance-program-financial-eligibility/download#page=25"

    def formula(person, period, parameters):
        p = parameters(period).gov.states.ma.dta.tcap
        spouse = _ssi_spouse_index(person, period.this_year)
        wages = person("ma_tcap_gross_earned_income", period)
        work_expenses = p.deductions.work_related_expenses.amount
        income = max_(wages - work_expenses, 0) + eaedc_individual_unearned_income(
            person, period
        )
        spouse_income = where(eaedc_excludes_all_income(person, period), 0, income)[
            np.maximum(spouse, 0)
        ]
        arrangement = person.spm_unit("ma_eaedc_living_arrangement", period)
        standard = p.eaedc.standard_assistance.amount.base[arrangement]
        return where(spouse >= 0, max_(spouse_income - standard, 0), 0)
