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
        "annual SSP is spread across the year. Date both changing payments "
        "by month, including zero months. Name only the beneficiary. Leave "
        "a parent who merely collects for a child unnamed to preserve the "
        "parent's SSI and SSP ($12,204 in the 2026 NYC example). Omit "
        "advances already recovered from reported gross SSI. No amount "
        "alone establishes repayment. With $11,928 gross SSI and $1,044 "
        "SSP, cash is $12,972 after omitting a repaid $4,776 advance. "
        "For a pregnant relative outside the child's case, name only her, "
        "use her separate return and enter distinct nonzero person IDs "
        "and both other parents' IDs for every minor, including a unique "
        "ID for an absent parent. One parent must live in the unit. "
        "A positive own-child count or caretaker role prevents this exception. "
        "Report genuinely separate cases in separate SPM units. In the "
        "2026 NYC sister example, identifying her raises cash from $4,776 "
        "to $14,244 in a shared unit. The three-person Family Assistance "
        "standard leaves cash $2,580 above the lawful $11,664 for separate "
        "cases. "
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
