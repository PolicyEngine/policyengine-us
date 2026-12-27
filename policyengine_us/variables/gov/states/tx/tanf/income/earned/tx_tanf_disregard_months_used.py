from policyengine_us.model_api import *


class tx_tanf_disregard_months_used(Variable):
    value_type = int
    entity = Person
    label = "Prior paid months of the Texas TANF 90% deduction in the current fixed 12-month period"
    definition_period = MONTH
    # A-1425.3 through A-1425.3.3. Receipt by the unit does not show
    # which workers used a deduction. Report zero when a new period begins.
    reference = "https://fhb.hhs.texas.gov/handbooks/texas-works-handbook/a-1420-types-deductions"
    defined_for = StateCode.TX
