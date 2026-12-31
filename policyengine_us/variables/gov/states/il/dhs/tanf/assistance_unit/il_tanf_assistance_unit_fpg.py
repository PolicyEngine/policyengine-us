from policyengine_us.model_api import *


class il_tanf_assistance_unit_fpg(Variable):
    value_type = float
    entity = SPMUnit
    label = "Illinois TANF assistance unit's federal poverty guideline"
    unit = USD
    definition_period = MONTH
    defined_for = StateCode.IL

    def formula(spm_unit, period, parameters):
        n = spm_unit("il_tanf_assistance_unit_size", period)
        return il_tanf_monthly_fpg(spm_unit, period, parameters, n)


def il_tanf_monthly_fpg(population, period, parameters, unit_size, update_month=10):
    state_group = population.household("state_group_str", period)
    year = period.start.year - (period.start.month < update_month)
    p_fpg = parameters(f"{year}-{update_month:02}-01").gov.hhs.fpg
    p1 = p_fpg.first_person[state_group]
    pn = p_fpg.additional_person[state_group]
    return (p1 + pn * (unit_size - 1)) / MONTHS_IN_YEAR
