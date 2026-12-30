from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.nv.dwss.tanf.income.nv_tanf_gross_earned_income import (
    nv_tanf_on_ssi,
)


class nv_tanf_countable_income(Variable):
    value_type = float
    entity = SPMUnit
    label = "Nevada TANF countable income"
    unit = USD
    definition_period = MONTH
    reference = (
        # PDF pages 21, 23, 25-26
        "https://www.dss.nv.gov/siteassets/dwss.nv.gov/ep-manual-section-a/chapter-a-600-budgeting-ada-8.2025.pdf#page=21",
        "https://www.dss.nv.gov/siteassets/dwss.nv.gov/content/eligibility/eligibility--payments/chapter-c_180.pdf#page=2",
    )
    defined_for = StateCode.NV

    def formula(spm_unit, period, parameters):
        return add(
            spm_unit,
            period,
            ["nv_tanf_countable_earned_income", "tanf_gross_unearned_income"],
        )

    def formula_2020_12_31(spm_unit, period, parameters):
        care = spm_unit("nv_tanf_dependent_care_deduction", period)
        earnings = spm_unit("nv_tanf_countable_earned_income", period)
        unearned = nv_tanf_included_unearned_income(spm_unit, period)
        return max_(earnings - care, 0) + unearned


def nv_tanf_included_unearned_income(spm_unit, period):
    person = spm_unit.members
    outside = person("nv_tanf_exclude_outside_earnings", period)
    included = ~outside & ~nv_tanf_on_ssi(person, period)
    return spm_unit.sum(included * person("tanf_gross_unearned_income", period))
