from policyengine_us.model_api import *
from policyengine_us.variables.household.expense.utilities.heating_type import (
    HeatingType,
)


class ar_liheap_elected_secondary_fuel(Variable):
    value_type = Enum
    possible_values = HeatingType
    default_value = HeatingType.UNSPECIFIED
    entity = SPMUnit
    definition_period = YEAR
    label = "Secondary fuel elected for Arkansas LIHEAP heating assistance"
    documentation = (
        "Secondary energy source to which the applicant requests the entire "
        "winter payment be applied under section 6.1. Leave unspecified "
        "when no election was made."
    )
    defined_for = StateCode.AR
    reference = "https://liheapch.acf.gov/docs/2026/manuals/AR_Manual_2026.pdf#page=73"
