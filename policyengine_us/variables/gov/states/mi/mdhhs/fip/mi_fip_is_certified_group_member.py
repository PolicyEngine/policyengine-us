from policyengine_us.model_api import *


class mi_fip_is_certified_group_member(Variable):
    value_type = bool
    entity = Person
    label = "Included in the Michigan FIP certified group"
    definition_period = MONTH
    reference = (
        "https://mdhhs-pres-prod.michigan.gov/olmweb/EX/BP/Public/BEM/210.pdf#page=8",
        "https://www.michigan.gov/mdhhs/-/media/Project/Websites/mdhhs/Inside-MDHHS/Reports-and-Statistics---Human-Services/State-Plans-and-Federal-Regulations/TANF_State_Plan_Effective_01-01-23_Rev-07-01-25.pdf#page=11",
    )
    defined_for = StateCode.MI

    def formula_2017(person, period, parameters):
        immigration_eligible = person("is_citizen_or_legal_immigrant", period.this_year)
        receives_ssi = person("ssi", period) > 0
        return immigration_eligible & ~receives_ssi
