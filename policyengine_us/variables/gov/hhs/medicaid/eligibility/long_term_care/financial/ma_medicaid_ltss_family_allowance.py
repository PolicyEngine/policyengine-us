from policyengine_us.model_api import *


class ma_medicaid_ltss_family_allowance(Variable):
    value_type = float
    entity = Person
    unit = USD
    definition_period = MONTH
    label = "Massachusetts Medicaid LTSS family-maintenance-needs allowance"
    documentation = (
        "Monthly family-maintenance-needs deduction for eligible minor or "
        "dependent children, parents, or siblings residing with the community "
        "spouse under 130 CMR 520.026(C)."
    )
    reference = (
        "https://www.law.cornell.edu/regulations/massachusetts/130-CMR-520-026",
    )
    default_value = 0

    def formula(person, period, parameters):
        return np.zeros(person.count, dtype=np.float32)
