from policyengine_us.model_api import *


class pays_shelter_and_care_costs(Variable):
    value_type = bool
    entity = Person
    label = "Pays and is billed for shelter and dependent care"
    definition_period = YEAR
    default_value = False
    documentation = (
        "True if this person, alone or with others, pays and is billed for "
        "shelter and dependent care. Mark each such person. Where payer "
        "rules apply, unmarked members' rent and property taxes count in "
        "full. Marked members share unit costs equally. Only a marked "
        "ineligible member's costs can be reduced. Leave everyone unmarked "
        "if billing and payment differ or are unknown. SNAP then splits "
        "all costs evenly among the SPM unit's members."
    )
    reference = (
        "https://www.ecfr.gov/current/title-7/section-273.11#p-273.11(c)(2)(iii)",
        "https://www.ecfr.gov/current/title-7/section-273.11#p-273.11(d)(1)",
    )
