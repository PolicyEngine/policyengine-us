from policyengine_us.model_api import *


class medicaid_ltss_ltci_explicit_input_marker(Variable):
    value_type = bool
    entity = Person
    label = "Internal marker for explicit LTSS LTCI reimbursement input"
    definition_period = MONTH
    default_value = False
    set_input = None
    documentation = (
        "Internal marker set by situation preprocessing and set_input when "
        "medicaid_ltss_long_term_care_insurance_income is explicitly supplied "
        "for a person, allowing sparse simulations with reformed LTCI formulas "
        "to preserve explicit inputs on specified rows while still evaluating "
        "the formula for omitted rows."
    )

    def formula(person, period, parameters):
        return False
