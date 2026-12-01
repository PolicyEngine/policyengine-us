from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.hhs_smi import smi


def monthly_family_limit(spm_unit, period, parameters):
    p = parameters(period).gov.states.sc.dss.ccap.income
    enrolled = spm_unit("sc_ccap_enrolled", period)
    rate = where(enrolled, p.exit_rate, p.entrance_rate)
    size = spm_unit("spm_unit_size", period.this_year)
    state = spm_unit.household("state_code_str", period.this_year)
    annual_limit = np.floor(smi(size, state, period, parameters) * rate + 0.5)
    published = p.published_annual_limits
    if published:
        last_size = len(published)
        annual_limit = where(
            size <= last_size,
            np.take(published, clip(size, 1, last_size) - 1),
            annual_limit,
        )
    return annual_limit.astype(np.float32) / MONTHS_IN_YEAR


def income_eligible(spm_unit, period, monthly_income, monthly_limit):
    person = spm_unit.members
    foster = person("is_in_foster_care", period)
    other_eligible_child = person("sc_ccap_eligible_child", period) & ~foster
    foster_only = spm_unit.any(foster) & ~spm_unit.any(other_eligible_child)
    foster_income_eligible = spm_unit.any(
        person("sc_ccap_foster_income_eligible", period)
    )
    return where(foster_only, foster_income_eligible, monthly_income <= monthly_limit)


class sc_ccap_income_eligible(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Eligible for South Carolina CCAP based on income"
    documentation = (
        "From October 2025, the family test uses the SMI in effect in the "
        "eligibility month and the annual limits in the standalone DSS standards. "
        "Units whose only eligible children are in foster care use the child test."
    )
    definition_period = MONTH
    defined_for = StateCode.SC
    reference = (
        "https://scchildcare.org/media/pskhwthx/income-guidelines-2025-2026.pdf#page=1",
        "https://scchildcare.org/media/l3mj1s4l/income-guidelines-effective-october12026.pdf#page=1",
        # PDF pages 89 and 114.
        "https://scchildcare.org/media/4ajlv0j0/october2026policymanual.pdf#page=89",
    )

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.states.sc.dss.ccap.income
        enrolled = spm_unit("sc_ccap_enrolled", period)
        rate = where(enrolled, p.exit_rate, p.entrance_rate)
        monthly_limit = spm_unit("hhs_smi", period) * rate
        if p.entrance_rate < p.exit_rate:
            monthly_limit = np.floor(monthly_limit + 0.5)
        monthly_income = spm_unit("sc_ccap_countable_income", period)
        return income_eligible(spm_unit, period, monthly_income, monthly_limit)

    def formula_2025_10_01(spm_unit, period, parameters):
        monthly_limit = monthly_family_limit(spm_unit, period, parameters)
        monthly_income = spm_unit("sc_ccap_budgeted_monthly_income", period)
        return income_eligible(spm_unit, period, monthly_income, monthly_limit)
