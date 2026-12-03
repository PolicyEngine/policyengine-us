from policyengine_us.model_api import *


class ca_tanf_other_unearned_income(Variable):
    value_type = float
    entity = SPMUnit
    label = "California CalWORKs other unearned income"
    unit = USD
    definition_period = YEAR
    defined_for = StateCode.CA
    reference = (
        # PDF pages 11-12,17,39,48
        "https://www.cdss.ca.gov/ord/entres/getinfo/pdf/10EAS.pdf#page=11",
        "https://cdss.ca.gov/Portals/9/Additional-Resources/Letters-and-Notices/ACLs/2021/21-22.pdf#page=3",
        "https://www.cdss.ca.gov/Portals/9/Additional-Resources/Letters-and-Notices/ACWDL/2021/ACWDL_Pandemic%20_9-3-21.pdf?ver=2021-09-03-165638-840#page=5",
    )

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.states.ca.cdss.tanf.cash.income.sources
        return add(spm_unit, period, p.other_unearned)

    def formula_2022(spm_unit, period, parameters):
        # The annual UI input combines regular UI and exempt pandemic
        # supplements. Start with the first full year after they ended.
        other_income = ca_tanf_other_unearned_income.formula(
            spm_unit, period, parameters
        )
        person = spm_unit.members
        unemployment = person("unemployment_compensation", period)
        # MPP 44-133.21 excludes recipients' own income.
        receives_ssi_ssp_or_capi = (
            (person("ssi", period, options=[ADD]) > 0)
            | (person("ca_state_supplement_person", period, options=[ADD]) > 0)
            | (person("ca_capi_person", period, options=[ADD]) > 0)
        )
        countable_unemployment = where(receives_ssi_ssp_or_capi, 0, unemployment)
        return other_income + spm_unit.sum(countable_unemployment)
