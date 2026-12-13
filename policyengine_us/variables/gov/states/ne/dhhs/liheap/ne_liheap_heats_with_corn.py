from policyengine_us.model_api import *


class ne_liheap_heats_with_corn(Variable):
    value_type = bool
    entity = SPMUnit
    definition_period = YEAR
    default_value = False
    label = "Heats primarily with corn for Nebraska LIHEAP"
    documentation = (
        "Whether the household's primary heating fuel is corn. heating_type has "
        "no corn value, so a corn-heating household reports heating_type OTHER "
        "(with its corn bill in other_heating_fuel_expense) and sets this input. "
        "Nebraska's heating payment table pays corn from the natural gas, "
        "electricity and coal column."
    )
    defined_for = StateCode.NE
    reference = "https://dhhs.ne.gov/Guidance%20Docs/Low%20Income%20Home%20Energy%20Assistance%20Program%20%28LIHEAP%29%20Guidance%20Document.pdf#page=3"
