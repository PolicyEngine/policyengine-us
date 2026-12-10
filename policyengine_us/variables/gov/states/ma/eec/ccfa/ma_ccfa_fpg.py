from policyengine_us.model_api import *


def ccfa_monthly_fpg(spm_unit, period, parameters, family_size):
    state_group = spm_unit.household("state_group_str", period.this_year)
    # The October fee chart uses the guidelines published earlier that year.
    fiscal_year_start = period.start.year - (period.start.month < 10)
    p = parameters(f"{fiscal_year_start}-10-01").gov.hhs.fpg
    return (
        p.first_person[state_group]
        + p.additional_person[state_group] * (family_size - 1)
    ) / MONTHS_IN_YEAR


class ma_ccfa_fpg(Variable):
    value_type = float
    entity = SPMUnit
    label = "Massachusetts Child Care Financial Assistance (CCFA) monthly federal poverty guideline"
    definition_period = MONTH
    unit = USD
    defined_for = StateCode.MA
    reference = (
        "https://malegislature.gov/Laws/GeneralLaws/PartI/TitleII/Chapter15D/Section2",
        "https://www.mass.gov/doc/fy27-parent-fee-chart/download",
    )

    def formula(spm_unit, period, parameters):
        size = spm_unit("spm_unit_size", period.this_year)
        return ccfa_monthly_fpg(spm_unit, period, parameters, size)
