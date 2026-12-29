from policyengine_us.model_api import *


class aca_base_income_entered(Variable):
    value_type = bool
    entity = TaxUnit
    label = "Medicaid MAGI supplied for this tax unit"
    definition_period = YEAR
    documentation = (
        "Records a supplied medicaid_magi, including zero, "
        "before missing entries are filled. Applies only to the year entered."
    )

    def formula(tax_unit, period, parameters):
        return False
