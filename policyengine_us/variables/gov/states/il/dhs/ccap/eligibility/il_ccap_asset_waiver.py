from policyengine_us.model_api import *


class il_ccap_asset_waiver(Variable):
    value_type = bool
    entity = SPMUnit
    definition_period = MONTH
    label = "Illinois CCAP approved family asset waiver for this determination"
    defined_for = StateCode.IL
    documentation = (
        "Supply only a waiver granted under the applicable plan, including "
        "approved priority essential workers during the COVID-19 emergency "
        "and qualifying Protective Services approvals under the 2022-24 plan."
    )
    reference = (
        "https://www.dhs.state.il.us/page.aspx?item=105552#a_toc18",
        "https://www.dhs.state.il.us/page.aspx?item=135306#a_toc43",
        "https://idec.illinois.gov/content/dam/soi/en/web/idec/documents/policies/ACF-118%20CCDF%20FFY%202025-2027%20For%20Illinois%20Amend%202.pdf#page=24",
    )
