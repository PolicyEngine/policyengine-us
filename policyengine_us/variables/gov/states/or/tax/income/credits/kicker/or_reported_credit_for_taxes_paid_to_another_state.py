from policyengine_us.model_api import *
from policyengine_us.tools.or_kicker import OR_MISSING_REPORTED_SENTINEL


class or_reported_credit_for_taxes_paid_to_another_state(Variable):
    value_type = float
    entity = TaxUnit
    label = "Oregon other-state tax credit reported for an individual tax unit"
    unit = USD
    definition_period = YEAR
    default_value = OR_MISSING_REPORTED_SENTINEL
    set_input = set_input_divide_by_period
    hidden_input = True
    documentation = (
        "Stores supplied annual Oregon other-state tax credit in situations where "
        "some tax units omit it. The extreme negative sentinel marks an omitted entry."
    )
    reference = "https://www.oregon.gov/dor/forms/FormsPubs/form-or-40-inst_101-040-1_2025.pdf#page=20"
