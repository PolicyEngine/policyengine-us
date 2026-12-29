from policyengine_us.model_api import *
from policyengine_us.tools.general import has_input_for_period
from policyengine_us.variables.gov.states.il.dhs.ccap.eligibility.il_ccap_smi import (
    il_ccap_annual_smi,
)
from policyengine_us.variables.gov.states.il.dhs.ccap.il_ccap_countable_income import (
    il_ccap_annual_countable_income,
)


def _yearly(spm_unit, period, parameters, variable, annual_amount):
    """Use twelve times an entered month in cents, or the 64-bit annual amount."""
    if has_input_for_period(spm_unit.simulation, variable, period):
        month = spm_unit(variable, period).astype(np.float64)
        return np.round(month, 2) * MONTHS_IN_YEAR
    return annual_amount(spm_unit, period, parameters)


class il_ccap_income_eligible(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Eligible for Illinois Child Care Assistance Program (CCAP) due to income"
    definition_period = MONTH
    reference = (
        "https://www.ilga.gov/commission/jcar/admincode/023/023020600B02300R.html",
        "https://www.ilga.gov/ftp/JCAR/AdminCode/023/023020600B02350R.html",
        "https://www.govinfo.gov/content/pkg/PLAW-113publ186/pdf/PLAW-113publ186.pdf#page=30",
        "https://www.dhs.state.il.us/page.aspx?item=173299",
        "https://www.dhs.state.il.us/page.aspx?item=178315",
        "https://www.dhs.state.il.us/page.aspx?item=10568",
        "https://www.dhs.state.il.us/page.aspx?item=118832",
        "https://www.illinois.gov/content/dam/soi/en/web/illinois/iisnewsattachments/20670-pritzker-administration-announces-expanded-child-care-assistance-program.pdf#page=1",
    )
    defined_for = StateCode.IL

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.states.il.dhs.ccap.income.income_limit
        # Compare yearly amounts in 64-bit. A stored month can be off by a
        # fraction of a cent, which moves a family at its limit above it.
        countable_income = _yearly(
            spm_unit,
            period,
            parameters,
            "il_ccap_countable_income",
            il_ccap_annual_countable_income,
        )
        enrolled_in_ccap = spm_unit("il_ccap_enrolled", period)
        initial_rate = p.new_applicants_rate
        if p.initial_2019.in_effect:
            initial_rate = p.initial_2019.rate
        if p.published_limits.in_effect:
            # Poverty guidelines are whole dollars a year. Rounding 12 times
            # the stored month to the cent gets them back.
            fpg = np.round(
                spm_unit("il_ccap_fpg", period).astype(np.float64) * MONTHS_IN_YEAR, 2
            )
            smi = _yearly(
                spm_unit, period, parameters, "il_ccap_smi", il_ccap_annual_smi
            )
            continuing_income_limit = where(
                p.smi_rate > 0,
                p.smi_rate * smi,
                p.redetermination_rate * fpg,
            )
        else:
            fpg = spm_unit("spm_unit_fpg", period.this_year).astype(np.float64)
            smi = spm_unit("hhs_smi", period.this_year).astype(np.float64)
            continuing_income_limit = max_(
                p.smi_rate * smi,
                p.redetermination_rate * fpg,
            )
        income_limit = where(
            enrolled_in_ccap,
            continuing_income_limit,
            initial_rate * fpg,
        )
        if p.published_limits.in_effect:
            # Illinois publishes whole-dollar monthly limits.
            income_limit = (
                np.floor(income_limit / MONTHS_IN_YEAR + 0.5) * MONTHS_IN_YEAR
            )
            # Apply the federal applicant ceiling after rounding the Illinois
            # schedule so rounding cannot admit income above 85% of SMI.
            federal_limit = parameters(period).gov.hhs.ccdf.income_limit_smi * smi
            income_limit = where(
                enrolled_in_ccap, income_limit, min_(income_limit, federal_limit)
            )
        # "At or below": drop the limit's fraction of a cent. The inner
        # rounding only clears 64-bit noise.
        limit_cents = np.floor(np.round(income_limit * 100, 4))
        return np.round(countable_income * 100) <= limit_cents
