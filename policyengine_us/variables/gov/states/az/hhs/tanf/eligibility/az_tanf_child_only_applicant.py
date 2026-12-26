from policyengine_us.model_api import *


class az_tanf_child_only_applicant(Variable):
    value_type = bool
    entity = Person
    label = "Dependent child included in an Arizona TANF non-parent child-only case"
    definition_period = YEAR
    # A.R.S. § 46-292(P)(2)
    reference = "https://www.azleg.gov/ars/46/00292.htm"
    defined_for = StateCode.AZ
    documentation = (
        "Set for each dependent child for whom a non-parent relative requests "
        "assistance without applying for or receiving assistance themselves. "
        "The relative chooses whether to apply too, so the model does not infer it."
    )
