from policyengine_us.model_api import *


class tx_tanf_disregard_unavailable(Variable):
    value_type = bool
    entity = Person
    label = "Texas TANF worker declined or is otherwise barred from the 90% deduction this month"
    definition_period = MONTH
    # A-1425.3 through A-1425.3.3. Report the worker's current status
    # separately from the number of paid uses in the fixed period.
    reference = "https://fhb.hhs.texas.gov/handbooks/texas-works-handbook/a-1420-types-deductions"
    defined_for = StateCode.TX
