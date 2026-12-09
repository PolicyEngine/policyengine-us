from policyengine_us.model_api import *


class medicaid_ltss_qit_adjusted_earned_income_precision_residual(Variable):
    value_type = float
    entity = Person
    label = "Medicaid LTSS QIT-adjusted earned income float32 precision residual"
    unit = USD
    definition_period = MONTH
    default_value = 0.0
    documentation = (
        "Internal residual (float64 input minus float32 stored value) captured "
        "for explicit medicaid_ltss_qit_adjusted_earned_income inputs so "
        "cent-exact boundaries above $131,072 (e.g. $131,072.04) never lose "
        "precision."
    )

    def formula(person, period, parameters):
        return np.zeros(person.count, dtype=np.float32)
