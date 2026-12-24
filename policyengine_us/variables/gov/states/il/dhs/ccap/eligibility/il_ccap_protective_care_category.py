from policyengine_us.model_api import *


class ILCCAPProtectiveCareCategory(Enum):
    NONE = "No qualifying referral"
    INTACT = "Transition from IDCFS Intact Family Services"
    DEPLOYED = "Military deployment away from home"
    YOUTH = "Parenting youth in care"
    EXTENDED = "Extended Family Support Program"


class il_ccap_protective_care_category(Variable):
    value_type = Enum
    possible_values = ILCCAPProtectiveCareCategory
    default_value = ILCCAPProtectiveCareCategory.NONE
    entity = SPMUnit
    definition_period = MONTH
    label = "Illinois CCAP approved protective care eligibility category"
    documentation = (
        "Supply the referral approved for the service month. Local active duty "
        "can qualify for a copay exemption without a deployment waiver."
    )
    defined_for = StateCode.IL
    reference = (
        "https://www.dhs.state.il.us/page.aspx?item=145162",
        "https://www.dhs.state.il.us/page.aspx?item=145163",
        "https://www.dhs.state.il.us/page.aspx?item=154623",
        "https://www.dhs.state.il.us/page.aspx?item=154624",
        "https://idec.illinois.gov/content/dam/soi/en/web/idec/documents/policies/ACF-118%20CCDF%20FFY%202025-2027%20For%20Illinois%20Amend%202.pdf#page=24",
    )
