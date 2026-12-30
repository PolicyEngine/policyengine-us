from policyengine_us.model_api import *


class tx_tanf_has_qualifying_child(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Has a qualifying child for Texas TANF"
    definition_period = MONTH
    reference = (
        "https://fhb.hhs.texas.gov/handbooks/texas-works-handbook/a-220-tanf",
        "https://fhb.hhs.texas.gov/handbooks/texas-works-handbook/c-110-tanf",
    )
    defined_for = StateCode.TX

    def formula(spm_unit, period, parameters):
        return spm_unit.any(spm_unit.members("tx_tanf_eligible_child", period))

    def formula_2026_10_01(spm_unit, period, parameters):
        person = spm_unit.members
        has_eligible_child = spm_unit.any(person("tx_tanf_eligible_child", period))
        has_eligible_parent = spm_unit.any(person("tx_tanf_eligible_parent", period))

        # The recipient chart includes caretakers of children receiving SSI.
        receives_ssi = person("receives_ssi", period) | (person("ssi", period) > 0)
        age_eligible = person("tx_tanf_age_eligible_child", period)
        immigration_eligible = person("is_citizen_or_legal_immigrant", period.this_year)
        has_ssi_child = spm_unit.any(receives_ssi & age_eligible & immigration_eligible)
        is_continuing_recipient = spm_unit("tx_tanf_is_continuing_recipient", period)
        return has_eligible_child | (
            is_continuing_recipient & has_eligible_parent & has_ssi_child
        )
