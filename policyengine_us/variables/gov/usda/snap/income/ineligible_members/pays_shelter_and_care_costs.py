from policyengine_us.model_api import *


class pays_shelter_and_care_costs(Variable):
    value_type = bool
    entity = Person
    label = "Pays the SPM unit's shelter and dependent care costs"
    definition_period = YEAR
    default_value = False
    documentation = (
        "Whether this person pays, or is billed for, the shelter and dependent "
        "care costs that are entered for the whole SPM unit: mortgage payments, "
        "homeowners insurance, homeowners association fees, child care and care "
        "of a disabled adult. People marked here pay equal parts. SNAP counts "
        "only part of what an ineligible member pays. If no one is marked, "
        "SNAP assumes that each member pays the same amount. Rent and property "
        "taxes are entered for the person who pays them."
    )
    reference = (
        "https://www.ecfr.gov/current/title-7/section-273.11#p-273.11(c)(2)(iii)",
        "https://www.ecfr.gov/current/title-7/section-273.11#p-273.11(d)(1)",
    )
