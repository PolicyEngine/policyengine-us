from policyengine_us.model_api import *


class ca_tanf_months_since_qualifying_subsidized_employment_ended(Variable):
    value_type = int
    entity = SPMUnit
    label = "Calendar months since qualifying CalWORKs subsidized employment ended"
    definition_period = MONTH
    defined_for = StateCode.CA
    reference = "https://cdss.ca.gov/ord/entres/getinfo/pdf/11EAS.pdf#page=11"
    documentation = (
        "For a family reapplying after leaving aid due to AB 98 or expanded "
        "subsidized employment under EAS 44-207.111, enter the number of calendar "
        "months from the end of that employment to the reapplication month. "
        "An entry applies only to the month supplied. The default of zero signals "
        "no qualifying reapplication in that month."
    )

    def formula(spm_unit, period, parameters):
        # Default unreported months to zero so a past reapplication cannot carry forward.
        return 0
