from policyengine_us.model_api import *


class il_tanf_lpr_wait_exempt(Variable):
    value_type = bool
    entity = Person
    definition_period = YEAR
    label = "Exempt from the Illinois TANF lawful permanent resident waiting period"
    documentation = (
        "Set for a lawful permanent resident who resided in the United States "
        "on August 21, 1996, or was admitted in or adjusted from an Illinois "
        "TANF category exempt from the wait, such as asylum. Also set for a "
        "lawful permanent resident who qualifies for the Illinois TANF "
        "military exemption through their service or a family member's service."
    )
    reference = (
        "https://www.dhs.state.il.us/page.aspx?item=13105",  # PM 03-01-02-c
        "https://www.dhs.state.il.us/page.aspx?item=13175",  # PM 03-01-02-d
        "https://www.dhs.state.il.us/page.aspx?item=13183",  # PM 03-01-02-g
    )
    defined_for = StateCode.IL
