from policyengine_us.model_api import *


class ut_medicaid_worker_hcb_waiver(Variable):
    entity = Person
    value_type = bool
    label = "Utah household member eligible for an HCB waiver"
    definition_period = MONTH
    documentation = (
        "Report HCB waiver eligibility for each household member to exclude "
        "them from the Medicaid Work Incentive household size."
    )
    reference = (
        "https://oepmanuals.dhhs.utah.gov/400/462-1_MWI_Income_and_Premium_Tests.htm"
    )
    defined_for = StateCode.UT

    def formula(person, period, parameters):
        return False
