from policyengine_us.model_api import *


class al_ssp_home_care_payment_late(Variable):
    value_type = bool
    entity = Person
    label = "Alabama SSP home care payment deadline missed"
    definition_period = MONTH
    defined_for = StateCode.AL
    reference = (
        "https://admincode.alaleg.gov/api/chapter/660-2-4#page=9",
        "https://dhr.alabama.gov/wp-content/uploads/2022/04/Appendix-N-Sec-2-Public-Assistance-Payment-Manual.pdf#page=103",
    )
    documentation = (
        "Enter true for the month of care if the recipient failed to pay "
        "within the agency billing cycle or, for an individual provider, "
        "by the end of the following month or an earlier required deadline. "
        "Omission assumes timely payment. After a break in eligibility, clear "
        "the continuing home care cohort flags for subsequent months."
    )
