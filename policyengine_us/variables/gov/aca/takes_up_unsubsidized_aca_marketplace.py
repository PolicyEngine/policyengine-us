from policyengine_us.model_api import *


class takes_up_unsubsidized_aca_marketplace(Variable):
    value_type = bool
    entity = TaxUnit
    label = "Takes up unsubsidized ACA Marketplace coverage"
    documentation = (
        "Whether a tax unit that receives no positive federal ACA premium tax "
        "credit and no positive state Marketplace premium subsidy still "
        "purchases full-price unsubsidized Marketplace coverage. Defaults to "
        "True so single-household calculations continue to price unsubsidized "
        "Marketplace coverage when takes_up_aca_if_eligible is True; microdata "
        "datasets set this to False for non-buyers and calibrate True to "
        "unsubsidized Marketplace enrollment."
    )
    definition_period = YEAR
    default_value = True
