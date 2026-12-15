from policyengine_us.model_api import *


class ga_snap_has_verified_zero_utility_bill(Variable):
    value_type = bool
    entity = SPMUnit
    definition_period = MONTH
    label = "Georgia SNAP assistance unit has a verified zero-dollar utility bill"
    documentation = (
        "Distinguishes a verified zero charge from a month with no reported "
        "bill. Positive verified charges are entered directly as amounts."
    )
    defined_for = StateCode.GA
    reference = "https://pamms.dhs.ga.gov/dfcs/snap/3617/#actual-utilities"

    def formula(spm_unit, period, parameters):
        # A bill belongs to its own month, so a month without an entry has no
        # verified zero bill. A formula stops Core carrying the input forward.
        return False
