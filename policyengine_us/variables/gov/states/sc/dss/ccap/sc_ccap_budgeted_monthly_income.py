from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.sc.dss.ccap.eligibility.sc_ccap_income_eligible import (
    monthly_family_limit,
)


class sc_ccap_budgeted_monthly_income(Variable):
    value_type = float
    entity = SPMUnit
    label = "South Carolina CCAP representative monthly family income"
    documentation = (
        "Set to the representative monthly income DSS establishes when income "
        "is irregular. For a continuing award, an isolated spike bracketed by "
        "eligible months uses the prior month's income if the three-month "
        "average stays within the exit limit."
    )
    definition_period = MONTH
    unit = USD
    defined_for = StateCode.SC
    reference = (
        "https://www.ecfr.gov/current/title-45/section-98.21#p-98.21(c)",
        "https://scchildcare.org/media/4ajlv0j0/october2026policymanual.pdf#page=46",
    )

    def formula(spm_unit, period, parameters):
        return spm_unit("sc_ccap_countable_income", period)

    def formula_2026_10_01(spm_unit, period, parameters):
        income = spm_unit("sc_ccap_countable_income", period)
        enrolled = spm_unit("sc_ccap_enrolled", period)
        if not enrolled.any():
            return income

        limit = monthly_family_limit(spm_unit, period, parameters)
        previous = period.offset(-1, MONTH)
        following = period.offset(1, MONTH)
        continuous = (
            enrolled
            & spm_unit("sc_ccap_enrolled", previous)
            & spm_unit("sc_ccap_enrolled", following)
        )
        if not continuous.any():
            return income

        prior = spm_unit("sc_ccap_countable_income", previous)
        later = spm_unit("sc_ccap_countable_income", following)
        temporary_spike = (
            continuous
            & (income > limit)
            & (prior <= limit)
            & (later <= limit)
            & ((prior + income + later) / 3 <= limit)
        )
        return where(temporary_spike, prior, income)
