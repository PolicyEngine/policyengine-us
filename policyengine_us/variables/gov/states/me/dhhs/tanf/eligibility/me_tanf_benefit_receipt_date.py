from policyengine_us.model_api import *


class me_tanf_benefit_receipt_date(Variable):
    value_type = date
    entity = SPMUnit
    label = "Maine TANF benefit receipt date"
    documentation = "Benefit receipt date in the calculation month. A date in another month doesn't count. Defaults to the first day of the calculation month."
    definition_period = MONTH
    default_value = date.min
    reference = "https://legislature.maine.gov/statutes/22/title22sec3762.pdf#page=3"
