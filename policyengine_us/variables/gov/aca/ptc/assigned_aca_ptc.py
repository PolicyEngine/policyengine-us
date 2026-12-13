from policyengine_us.model_api import *


class assigned_aca_ptc(Variable):
    value_type = float
    entity = TaxUnit
    label = "Assigned ACA premium tax credit for tax unit"
    documentation = (
        "The available ACA premium tax credit (aca_ptc) for a tax unit that "
        "takes up subsidized Marketplace coverage (effective_takes_up_aca), "
        "and zero otherwise. This is the amount before the cap at the coverage "
        "family's selected-plan premium applied by used_aca_ptc."
    )
    unit = USD
    definition_period = YEAR
    reference = "https://www.law.cornell.edu/uscode/text/26/36B"

    def formula(tax_unit, period, parameters):
        return tax_unit("aca_ptc", period) * tax_unit("effective_takes_up_aca", period)
