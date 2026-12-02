from policyengine_us.model_api import *


def _issued_payment(spm_unit, period, parameters, child_care_deduction=0):
    minimum = parameters(period).gov.states.nd.dhs.tanf.benefit.minimum
    standard_of_need = spm_unit("nd_tanf_standard_of_need", period)
    countable_income = spm_unit("nd_tanf_countable_income", period)
    adjusted_income = max_(
        countable_income.astype(np.float64) - child_care_deduction, 0
    )
    grant = max_(standard_of_need - adjusted_income, 0)
    # Allow for binary32 storage and wage arithmetic at whole-dollar boundaries.
    tolerance = np.spacing(np.abs(countable_income)) + np.spacing(child_care_deduction)
    payment = np.floor(grant + where(adjusted_income > 0, tolerance, 0))
    return where(payment >= minimum, payment, 0)


class nd_tanf(Variable):
    value_type = float
    entity = SPMUnit
    label = "North Dakota Temporary Assistance for Needy Families"
    unit = USD
    definition_period = MONTH
    reference = (
        # PDF pages 31, 39
        "https://ndlegis.gov/information/acdata/pdf/75-02-01.2.pdf#page=31",
        "https://www.nd.gov/dhs/policymanuals/40019/400_19_110_20.htm",
    )
    defined_for = "nd_tanf_eligible"

    def formula(spm_unit, period, parameters):
        return _issued_payment(spm_unit, period, parameters)

    def formula_2026_04_01(spm_unit, period, parameters):
        expenses = spm_unit("nd_tanf_work_child_care_expenses", period)
        ccap_paid = spm_unit("nd_tanf_ccap_pays_for_care", period)
        child_care_deduction = where(ccap_paid, 0, max_(expenses, 0))
        return _issued_payment(spm_unit, period, parameters, child_care_deduction)
