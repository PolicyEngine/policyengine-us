from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.hhs_smi import smi
from policyengine_us.variables.gov.states.ok.dhs.ccs.eligibility.ok_ccs_certified_assets import (
    certifications,
)


class ok_ccs_income_eligible(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Oklahoma Child Care Subsidy income eligible"
    definition_period = MONTH
    defined_for = StateCode.OK
    reference = (
        "https://okrules.elaws.us/oac/340:40-7-13",
        "https://oklahoma.gov/content/dam/ok/en/okdhs/documents/searchcenter/okdhsformresults/c-4.pdf#page=2",
        "https://oklahoma.gov/okdhs/newsroom/2026/september/comm252026.html",
    )

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.states.ok.dhs.ccs.income
        countable_income = spm_unit("ok_ccs_countable_income", period)
        # The adjusted monthly income is compared to the Appendix C-4 income
        # threshold for the family size; income above the threshold closes
        # the case (OAC 340:40-7-13).
        size = spm_unit("spm_unit_size", period.this_year)
        chart_limit = p.limit.calc(size)
        if not p.smi_rate.in_effect:
            return countable_income <= chart_limit

        # The notice sets one share of the state median income to enter and
        # another to renew. Appendix C-4 rounds to the nearest dollar and
        # stops at its largest family size.
        enrolled = spm_unit("ok_ccs_enrolled", period)
        rate = where(enrolled, p.smi_rate.renewal, p.smi_rate.entry)
        chart_size = min_(size, p.limit.thresholds[-1])
        state = spm_unit.household("state_code_str", period.this_year)
        monthly_smi = smi(chart_size, state, period, parameters) / MONTHS_IN_YEAR
        smi_limit = np.floor(monthly_smi * rate + 0.5)

        # A family approved before the shares took effect keeps the chart
        # limit until it renews. Its latest certification marks the approval.
        keeps_chart_limit = np.zeros(spm_unit.count, dtype=bool)
        smi_rate = parameters.gov.states.ok.dhs.ccs.income.smi_rate
        for month, assets in certifications(spm_unit, period):
            keeps_chart_limit = where(
                assets >= 0, not smi_rate.in_effect(month.start), keeps_chart_limit
            )
        return countable_income <= where(keeps_chart_limit, chart_limit, smi_limit)
