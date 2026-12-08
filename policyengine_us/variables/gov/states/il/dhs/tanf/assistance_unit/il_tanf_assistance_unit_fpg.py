from policyengine_us.model_api import *


def il_tanf_monthly_fpg(period, parameters, size, state_group, update_month):
    year = period.start.year - (period.start.month < update_month)
    fpg = parameters(f"{year}-{update_month:02}-01").gov.hhs.fpg
    return (
        fpg.first_person[state_group] + fpg.additional_person[state_group] * (size - 1)
    ) / MONTHS_IN_YEAR


class il_tanf_assistance_unit_fpg(Variable):
    value_type = float
    entity = SPMUnit
    label = "Illinois TANF assistance unit's federal poverty guideline"
    definition_period = MONTH
    defined_for = StateCode.IL

    def formula(spm_unit, period, parameters):
        n = spm_unit("il_tanf_assistance_unit_size", period)
        state_group = spm_unit.household("state_group_str", period)
        return il_tanf_monthly_fpg(period, parameters, n, state_group, 10)
