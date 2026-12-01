from policyengine_us.model_api import *


class marital_unit_lived_apart(Variable):
    value_type = bool
    entity = MaritalUnit
    label = "Marital unit spouses lived apart during the claim year"
    definition_period = YEAR
    documentation = (
        "Whether either spouse in an inferred couple reported living apart "
        "in this year. Membership is fixed across the simulation."
    )

    def formula(marital_unit, period, parameters):
        return marital_unit.filled_array(False)
