from policyengine_us.model_api import *


class income_tax_excluding_ptc(Variable):
    value_type = float
    entity = TaxUnit
    label = "income tax (excluding PTC)"
    unit = USD
    definition_period = YEAR
    adds = ["income_tax"]
    # income_tax includes the repayment of excess advance payments; the extra
    # payments received offset it, as in household net income.
    subtracts = ["assigned_aca_ptc", "repaid_advance_ptc_in_force"]
