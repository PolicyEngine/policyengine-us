from policyengine_us.model_api import *
from policyengine_us.variables.household.expense.utilities.heating_type import (
    HeatingType,
)


class ar_liheap_requested_secondary_heating_type(Variable):
    value_type = Enum
    entity = SPMUnit
    possible_values = HeatingType
    default_value = HeatingType.NONE
    definition_period = YEAR
    defined_for = StateCode.AR
    label = "Arkansas LIHEAP secondary heating fuel the household asks to be paid on"
    documentation = (
        "The fuel of the household's secondary heating source, when the "
        "household asks Arkansas to apply its whole winter regular benefit to "
        "that source instead of the primary one. The benefit then comes from "
        "that fuel's matrix. NONE (the default) or UNSPECIFIED means no such "
        "request, so the primary fuel in heating_type sets the benefit. A "
        "request to split the benefit between two suppliers does not change the "
        "amount and is not entered here. A solar request or a request without "
        "a positive bill leaves the grant on the primary schedule."
    )
    reference = (
        # FFY 2026 manual sections 2.1, 6.1 and 7.1.1.
        # PDF pages 20-21, 73, 81
        "https://liheapch.acf.gov/docs/2026/manuals/AR_Manual_2026.pdf#page=73",
        # FFY 2025 manual section 6.1, the same rule.
        # PDF page 78
        "https://liheapch.acf.gov/docs/2025/manuals/AR_Manual_2025.pdf#page=78",
        # The application asks for a primary and a secondary heating source (page 3).
        "https://www.adeq.state.ar.us/energy/assistance/pdfs/liheap-application-form.pdf#page=3",
    )
