from policyengine_us.model_api import *


def il_tanf_monthly_fpg(spm_unit, period, parameters, unit_size):
    state_group = spm_unit.household("state_group_str", period)
    year = period.start.year
    month = period.start.month
    fpg_year = year if month >= 10 else year - 1
    p = parameters(f"{fpg_year}-10-01").gov.hhs.fpg
    return (
        p.first_person[state_group] + p.additional_person[state_group] * (unit_size - 1)
    ) / MONTHS_IN_YEAR


class il_tanf_assistance_unit_fpg(Variable):
    value_type = float
    entity = SPMUnit
    label = "Illinois TANF assistance unit's federal poverty guideline"
    unit = USD
    definition_period = MONTH
    defined_for = StateCode.IL

    def formula(spm_unit, period, parameters):
        unit_size = spm_unit("il_tanf_assistance_unit_size", period)
        return il_tanf_monthly_fpg(spm_unit, period, parameters, unit_size)
