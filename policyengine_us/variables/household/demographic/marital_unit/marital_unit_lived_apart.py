from policyengine_us.model_api import *


class marital_unit_lived_apart(Variable):
    value_type = bool
    entity = MaritalUnit
    label = "Marital unit spouses lived apart during the claim year"
    definition_period = YEAR
    documentation = (
        "Whether the returns of an inferred couple say that the two lived "
        "apart in this year and together in another. Membership is fixed "
        "across the simulation."
    )

    def formula(marital_unit, period, parameters):
        return marital_unit.filled_array(False)
