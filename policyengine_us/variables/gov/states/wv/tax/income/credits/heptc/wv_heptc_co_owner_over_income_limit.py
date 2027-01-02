from policyengine_us.model_api import *


class wv_heptc_co_owner_over_income_limit(Variable):
    value_type = bool
    entity = TaxUnit
    definition_period = YEAR
    default_value = False
    label = "West Virginia homestead co-owner exceeds the income limit"
    documentation = (
        "A co-owner of the homestead has income above the limit in "
        "W. Va. Code § 11-21-23(g), disqualifying the claimant from the "
        "homestead excess property tax credit. This bar applies to tax years "
        "beginning in 2012 or later."
    )
    reference = "https://code.wvlegislature.gov/11-21-23/"
    defined_for = StateCode.WV
