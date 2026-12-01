from policyengine_us.model_api import *


def _issued_payment(spm_unit, period, parameters, child_care_deduction=0):
    minimum = parameters(period).gov.states.nd.dhs.tanf.benefit.minimum
    standard_of_need = spm_unit("nd_tanf_standard_of_need", period)
    countable_income = spm_unit("nd_tanf_countable_income", period)
    adjusted_income = max_(countable_income - child_care_deduction, 0)
    payment = np.floor(max_(standard_of_need - adjusted_income, 0))
    return where(payment >= minimum, payment, 0)


class nd_tanf(Variable):
    value_type = float
    entity = SPMUnit
    label = "North Dakota Temporary Assistance for Needy Families"
    unit = USD
    definition_period = MONTH
    reference = (
        "https://ndlegis.gov/information/acdata/pdf/75-02-01.2.pdf#page=31",
        "https://ndlegis.gov/information/acdata/pdf/75-02-01.2.pdf#page=39",
        "https://www.nd.gov/dhs/policymanuals/40019/400_19_110_20.htm",
    )
    defined_for = "nd_tanf_eligible"

    def formula(spm_unit, period, parameters):
        return _issued_payment(spm_unit, period, parameters)

    def formula_2026_04_01(spm_unit, period, parameters):
        person = spm_unit.members
        caretaker = person("is_tax_unit_head_or_spouse", period)
        has_earnings = person("tanf_gross_earned_income", period) > 0
        working_caretaker = spm_unit.any(caretaker & has_earnings)
        receives_ccap = spm_unit("nd_ccap", period) > 0
        expenses = spm_unit("childcare_expenses", period)
        child_care_deduction = where(
            working_caretaker & ~receives_ccap, max_(expenses, 0), 0
        )
        return _issued_payment(spm_unit, period, parameters, child_care_deduction)
