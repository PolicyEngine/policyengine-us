from policyengine_us.model_api import *


class dc_tanf_is_assistance_unit_member(Variable):
    value_type = bool
    entity = Person
    label = "Member of the DC Temporary Assistance for Needy Families (TANF) assistance unit"
    definition_period = MONTH
    reference = (
        "https://code.dccouncil.gov/us/dc/council/code/sections/4-205.15#(e)(1)",
        "https://code.dccouncil.gov/us/dc/council/code/sections/4-205.05a#(a)",
        "https://dhs.dc.gov/sites/default/files/dc/sites/dhs/page_content/attachments/ESA_Policy_Manual_Combined.pdf#page=101",
    )
    defined_for = StateCode.DC

    def formula(person, period, parameters):
        # D.C. Code 4-205.15(e)(1) excludes "an individual who receives SSI
        # benefits", a parent or a child. Reported receipt counts too, because
        # the model can work out $0 for someone who gets SSI.
        receives_ssi = (person("ssi", period) > 0) | person("receives_ssi", period)
        # General Assistance for Children has an assistance unit of its own.
        gac_child = person("dc_gac_eligible_child", period)
        return ~receives_ssi & ~gac_child
