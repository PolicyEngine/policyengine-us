from policyengine_us.model_api import *


class ga_snap_verified_utility_bill(Variable):
    value_type = float
    entity = SPMUnit
    definition_period = MONTH
    unit = USD
    label = "Verified monthly bill for Georgia SNAP's single actual utility"
    documentation = (
        "The assistance unit's actual bill for the service in this month after "
        "discounts, before any adjustment for ineligible members."
    )
    defined_for = StateCode.GA
    reference = "https://pamms.dhs.ga.gov/dfcs/snap/3617/#actual-utilities"

    def formula(spm_unit, period, parameters):
        # A bill belongs to its own month, so a month without an entry has no
        # verified bill. A formula stops Core carrying the input forward.
        return 0
