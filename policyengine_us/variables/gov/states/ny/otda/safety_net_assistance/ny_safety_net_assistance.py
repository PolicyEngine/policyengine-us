from policyengine_us.model_api import *


class ny_safety_net_assistance(Variable):
    value_type = float
    entity = SPMUnit
    label = "New York Safety Net Assistance payments"
    definition_period = MONTH
    set_input = set_input_divide_by_period
    calculate_output = calculate_output_add
    default_value = 0
    unit = USD
    defined_for = StateCode.NY
    documentation = (
        "Records Safety Net Assistance payments received by the SPM unit "
        "during the month. A payment to a parent or caretaker stops modeled "
        "Family Assistance for that month. In a one-person unit it also "
        "stops SSI and the state supplement (Social Services Law § 158(2)). "
        "Name the recipient in census_group_income_sources_received using "
        "ny_safety_net_assistance or ny_safety_net_assistance_for_benefits. "
        "New York counts these payments as public "
        "assistance income for child care under 18 NYCRR 404.5(b)(5)(vi). "
        "Record a parent's or caretaker relative's receipt separately with "
        "ny_safety_net_assistance_received for CCAP categorical routes. "
        "For SNAP, enter the regular countable payment after any vendor or "
        "lump-sum exclusions. SNAP treats that amount as unearned income. "
        "Household benefits use this entry, so do not enter it "
        "again as general_assistance."
    )
    reference = (
        "https://ocfs.ny.gov/programs/childcare/regulations/404-Eligibility.pdf#page=10",
        "https://www.nysenate.gov/legislation/laws/SOS/158",
    )
