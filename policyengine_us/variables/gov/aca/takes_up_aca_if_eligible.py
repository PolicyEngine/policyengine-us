from policyengine_us.model_api import *


class takes_up_aca_if_eligible(Variable):
    value_type = bool
    entity = TaxUnit
    label = "Whether an eligible tax unit takes up ACA"
    documentation = (
        "Whether a tax unit takes up ACA Marketplace coverage when eligible "
        "for a positive federal premium tax credit or state Marketplace "
        "premium subsidy. Full-price unsubsidized Marketplace purchasing when "
        "no subsidy is available is controlled separately by "
        "takes_up_unsubsidized_aca_marketplace."
    )
    definition_period = YEAR
    default_value = True
