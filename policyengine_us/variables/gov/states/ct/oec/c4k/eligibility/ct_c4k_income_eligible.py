from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.ct.oec.c4k.ct_c4k_smi import (
    income_cents,
    monthly_smi_threshold_cents,
)


class ct_c4k_income_eligible(Variable):
    value_type = bool
    entity = SPMUnit
    definition_period = MONTH
    defined_for = StateCode.CT
    label = "Income eligible for Connecticut Care 4 Kids"
    reference = (
        "https://eregulations.ct.gov/eRegsPortal/Browse/RCSA/Title_17bSubtitle_17b-749Section_17b-749-05/",
        "https://www.cga.ct.gov/2023/rpt/pdf/2023-R-0249.pdf#page=3",
        "https://www.ctoec.org/forms-documents/oec-care-4-kids-transmittal-graduated-phase-out.pdf#page=1",
        "https://www.ctcare4kids.com/income-guidelines-for-new-applications/",
    )

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.states.ct.oec.c4k.income
        countable_income = spm_unit("ct_c4k_countable_income", period)
        smi = spm_unit("ct_c4k_smi", period) / MONTHS_IN_YEAR
        is_enrolled = add(spm_unit, period.this_year, ["is_enrolled_in_ccdf"]) > 0
        smi_limit = where(
            is_enrolled,
            p.continuing_limit_smi,
            p.initial_limit_smi,
        )
        return countable_income < smi * smi_limit

    def formula_2023_10_01(spm_unit, period, parameters):
        return meets_income_limit(
            spm_unit, period, parameters, inclusive_enrolled=False
        )

    def formula_2024_10_01(spm_unit, period, parameters):
        return meets_income_limit(spm_unit, period, parameters, inclusive_enrolled=True)


def meets_income_limit(spm_unit, period, parameters, *, inclusive_enrolled):
    p = parameters(period).gov.states.ct.oec.c4k.income
    countable_income = spm_unit("ct_c4k_countable_income", period)
    annual_smi = spm_unit("ct_c4k_smi", period)
    is_enrolled = add(spm_unit, period.this_year, ["is_enrolled_in_ccdf"]) > 0
    share = where(is_enrolled, p.continuing_limit_smi, p.initial_limit_smi)
    limit = monthly_smi_threshold_cents(annual_smi, share)
    cents = income_cents(countable_income)
    inclusive = is_enrolled & inclusive_enrolled
    return (annual_smi > 0) & where(inclusive, cents <= limit, cents < limit)
