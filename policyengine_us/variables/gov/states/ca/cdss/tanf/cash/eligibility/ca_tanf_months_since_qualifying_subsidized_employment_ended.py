from policyengine_us.model_api import *


class ca_tanf_months_since_qualifying_subsidized_employment_ended(Variable):
    value_type = int
    entity = SPMUnit
    label = "Calendar months since qualifying CalWORKs subsidized employment ended"
    definition_period = MONTH
    default_value = -1
    defined_for = StateCode.CA
    reference = (
        # AB 74 (2013), WIC 11322.63(b) and 11322.64(f).
        "https://www.leginfo.ca.gov/pub/13-14/bill/asm/ab_0051-0100/ab_74_bill_20130627_chaptered.html",
        # PDF pages 11, 16. MPP 44-207.111 and statutory references.
        "https://www.cdss.ca.gov/ord/entres/getinfo/pdf/11EAS.pdf#page=11",
    )
    documentation = (
        "For a family reapplying after leaving aid due to AB 98 or expanded "
        "subsidized employment under EAS 44-207.111, enter the number of calendar "
        "months from the end of that employment to the reapplication month. "
        "Enter 0 for a reapplication later in the same month. An entry applies "
        "only to the month supplied. The default of -1 means no reapplication."
    )

    def formula(spm_unit, period, parameters):
        # Reset unreported months so a past reapplication cannot carry forward.
        return -1
