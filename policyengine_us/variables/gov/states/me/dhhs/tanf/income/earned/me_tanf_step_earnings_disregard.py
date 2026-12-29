from policyengine_us.model_api import *


class me_tanf_step_earnings_disregard(Variable):
    value_type = float
    entity = Person
    label = "Maine TANF Step earnings disregard"
    documentation = (
        "Amount potentially disregarded under 22 M.R.S. § 3762(3)(B)(7-D)(a) "
        "or (b), based on qualifying wages or an increase in wages. Use 100% "
        "for Step one and 75% for Step two. The model checks whether applying "
        "the amount improves the basic grant."
    )
    unit = USD
    definition_period = MONTH
    reference = "https://legislature.maine.gov/statutes/22/title22sec3762.pdf#page=4"
