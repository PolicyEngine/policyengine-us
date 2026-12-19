from policyengine_us.model_api import *


class il_tanf_non_financial_eligible(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Eligible for Illinois Temporary Assistance for Needy Families (TANF) due to non financial requirements"
    definition_period = MONTH
    reference = (
        "https://www.dhs.state.il.us/page.aspx?item=13494",  # PM 04-01-04
        "https://www.dhs.state.il.us/page.aspx?item=13502",  # PM 04-01-06
        "https://www.dhs.state.il.us/page.aspx?item=13504",  # PM 04-01-07
    )
    defined_for = StateCode.IL

    def formula(spm_unit, period, parameters):
        demographic_eligible = (
            add(spm_unit, period, ["il_tanf_demographic_eligible_person"]) > 0
        )
        immigration_status_eligible = (
            add(
                spm_unit,
                period,
                ["il_tanf_immigration_status_eligible_person"],
            )
            > 0
        )
        return demographic_eligible & immigration_status_eligible

    def formula_2005_06_06(spm_unit, period, parameters):
        members = spm_unit.members
        demographic_eligible = members("il_tanf_demographic_eligible_person", period)
        immigration_eligible = members(
            "il_tanf_immigration_status_eligible_person", period
        )
        # An otherwise eligible child receiving SSI can qualify an adult
        # for the case only if the adult can receive a TANF payment.
        has_payment_member = spm_unit("il_tanf_assistance_unit_size", period) > 0
        return spm_unit.any(demographic_eligible & immigration_eligible) & (
            has_payment_member
        )
