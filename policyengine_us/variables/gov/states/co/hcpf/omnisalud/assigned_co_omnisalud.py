from policyengine_us.model_api import *


class assigned_co_omnisalud(Variable):
    value_type = float
    entity = TaxUnit
    label = "Assigned Colorado OmniSalud premium subsidy"
    unit = USD
    definition_period = YEAR
    reference = "https://connectforhealthco.com/get-started/omnisalud/"
    documentation = (
        "OmniSalud pays the premium only for participating tax units. "
        "Use the subsidized coverage choice directly because Colorado "
        "offers this coverage separately from the federal Marketplace."
    )

    def formula(tax_unit, period, parameters):
        return tax_unit("co_omnisalud", period) * tax_unit(
            "takes_up_aca_if_eligible", period
        )
