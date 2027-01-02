from policyengine_us.model_api import *


class dc_tanf_demographic_eligible_person(Variable):
    value_type = bool
    entity = Person
    definition_period = MONTH
    label = "Eligible person for DC Temporary Assistance for Needy Families (TANF) based on demographics"
    reference = (
        "https://code.dccouncil.gov/us/dc/council/code/sections/4-205.18",
        "https://code.dccouncil.gov/us/dc/council/code/sections/4-205.63",
        "https://code.dccouncil.gov/us/dc/council/code/sections/4-205.05a#(a)",
        "https://code.dccouncil.gov/us/dc/council/code/sections/4-205.15#(d)",
        "https://dhs.dc.gov/sites/default/files/dc/sites/dhs/page_content/attachments/ESA_Policy_Manual_Combined.pdf#page=101",
    )
    defined_for = StateCode.DC

    def formula(person, period, parameters):
        pap_eligible_child = person("dc_pap_eligible_child", period)
        related_to_head_or_spouse = person("is_related_to_head_or_spouse", period)
        pregnant = person("is_pregnant", period)
        immigration_status_eligible = person(
            "dc_tanf_immigration_status_eligible_person", period
        )

        # A pregnancy qualifies the family only if the pregnant person is in the
        # TANF unit. A related child who gets SSI isn't, but still qualifies the
        # caretaker (ESA Policy Manual, PDF page 101).
        member = person("dc_tanf_is_assistance_unit_member", period)

        return (pap_eligible_child & related_to_head_or_spouse) | (
            pregnant & immigration_status_eligible & member
        )
