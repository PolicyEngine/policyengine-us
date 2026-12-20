from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.tax_unit_fpg import fpg


class pa_liheap_income_limit(Variable):
    value_type = float
    entity = SPMUnit
    definition_period = YEAR
    unit = USD
    label = "Pennsylvania LIHEAP annual income limit"
    defined_for = StateCode.PA
    reference = (
        "https://web.archive.org/web/20251016232745/https://www.pa.gov/content/dam/copapwp-pagov/en/dhs/documents/services/assistance/documents/heating-assistance_liheap/2026-liheap-state-plan.pdf#page=10",
        # PDF pages 9 and 35
        "https://www.pa.gov/content/dam/copapwp-pagov/en/dhs/documents/services/assistance/documents/heating-assistance_liheap/2027-liheap-state-plan.pdf#page=9",
        "https://www.pa.gov/services/dhs/apply-for-the-low-income-home-energy-assistance-program-liheap",
    )

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.states.pa.dhs.liheap.eligibility
        size = spm_unit("pa_liheap_household_size", period)
        state_group = spm_unit.household("state_group_str", period)
        guideline = fpg(
            max_(size, 1),
            state_group,
            period,
            parameters,
            year_lag=p.fpg_year_lag,
        )
        # Calendar-year periods still use the January 1 limit. Rolling annual
        # periods can select the later guideline by their start date (DHS
        # effective February 1, 2026; FY2027 plan section 601.31).
        return where(size > 0, guideline * p.fpg_rate, 0)
