from policyengine_us.model_api import *


class ne_aabd_board_and_room_charge(Variable):
    value_type = float
    entity = Person
    label = "Nebraska AABD board and room charge"
    documentation = (
        "What this person pays each month for lodging, utilities and food, "
        "excluding personal needs. At 0, the state's maximum applies. When "
        "spouses share one budget, enter half of their combined charge for each. "
        "For drug treatment that Medicaid pays, choose long-term care as the "
        "living arrangement instead."
    )
    unit = USD
    definition_period = MONTH
    defined_for = StateCode.NE
    reference = (
        "https://dhhs.ne.gov/Guidance%20Docs/Title%20469%20-%20Assistance%20to%20the%20Aged%2C%20Blind%2C%20Disabled%20Program.pdf#page=3",
        "https://dhhs.ne.gov/Documents/Title-469-Complete.pdf#page=129",
    )
