from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.tax_unit_fpg import fpg


class ct_tfa_fpg(Variable):
    value_type = float
    entity = SPMUnit
    definition_period = MONTH
    unit = USD
    label = "Connecticut TFA monthly federal poverty guideline"
    defined_for = StateCode.CT
    reference = (
        "https://portal.ct.gov/dss/-/media/departments-and-agencies/dss/fact-sheets-and-issue-briefs/fact-sheets/dss-program-standards-chart.pdf#page=1",
        "https://portal.ct.gov/dss/-/media/departments-and-agencies/dss/fact-sheets-and-issue-briefs/fact-sheets/dss-program-standards-chart-effective-030126.pdf#page=1",
    )

    def formula(spm_unit, period, parameters):
        # Keep the federal TANF October vintage, with the state unit size.
        year = period.start.year - (period.start.month < 10)
        p = parameters(f"{year}-10-01").gov.hhs.fpg
        group = spm_unit.household("state_group_str", period.this_year)
        size = spm_unit("ct_tfa_unit_size", period)
        return (
            p.first_person[group] + p.additional_person[group] * (size - 1)
        ) / MONTHS_IN_YEAR

    def formula_2025_03_01(spm_unit, period, parameters):
        p = parameters(period).gov.states.ct.dss.tfa.payment
        size = spm_unit("ct_tfa_unit_size", period)
        state_group = spm_unit.household("state_group_str", period.this_year)
        annual_fpg = fpg(
            size,
            state_group,
            period,
            parameters,
            year_lag=period.start.month < p.fpg_year_start_month,
        )
        monthly_fpg = annual_fpg / MONTHS_IN_YEAR
        return np.ceil(monthly_fpg) if p.round_standards else monthly_fpg
