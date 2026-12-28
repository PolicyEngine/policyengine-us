from policyengine_us.model_api import *
from policyengine_us.variables.household.marginal_tax_rate_helpers import (
    compute_net_income_mtr,
)


class marginal_tax_rate_including_health_benefits(Variable):
    label = "Marginal tax rate including health benefits"
    documentation = (
        "Fraction of marginal income gains that do not increase household net income."
    )
    entity = Person
    definition_period = YEAR
    value_type = float
    unit = "/1"

    def formula(person, period, parameters):
        return compute_net_income_mtr(
            person,
            period,
            parameters,
            "household_net_income_including_health_benefits",
            "mtr_including_health_benefits",
        )
