from policyengine_us.model_api import *
from policyengine_us.variables.gov.aca.ptc.monthly_selected_marketplace_plan_premium_proxy import (
    MISSING_PLAN_PREMIUM,
)


class selected_marketplace_plan_premium_proxy(Variable):
    value_type = float
    default_value = MISSING_PLAN_PREMIUM
    entity = TaxUnit
    label = "Selected marketplace plan premium proxy"
    unit = USD
    definition_period = YEAR

    def formula(tax_unit, period, parameters):
        return np.sum(
            [
                max_(
                    0,
                    tax_unit("monthly_selected_marketplace_plan_premium_proxy", month),
                )
                for month in period.get_subperiods(MONTH)
            ],
            axis=0,
        )
