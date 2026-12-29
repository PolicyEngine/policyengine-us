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
        "Family Assistance for that month. Under Social Services Law §§ 158–159, "
        "only a sole member or named recipient loses calculated SSI and SSP. "
        "A positive entered SSP keeps SSI on, even in payment months when "
        "annual SSP is spread across the year. Enter each changing stream "
        "by month because annual totals cannot establish transition dates. "
        "For example, a 2026 New York City switch after three $398 payments "
        "gives $15,237 net with dated payments. With annual assistance, "
        "entering annual SSI or SSP instead gives estimates of $14,454 or "
        "$17,025 respectively. In other examples, naming the older spouse "
        "removes $12,204 of SSI and SSP, and naming a pregnant spouse removes "
        "$6,888 of Family Assistance offset by $2,852 more SNAP ($4,036 net). "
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
        "https://www.nysenate.gov/legislation/laws/SOS/159",
    )
