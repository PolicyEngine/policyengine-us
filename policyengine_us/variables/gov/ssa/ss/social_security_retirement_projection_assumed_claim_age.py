from policyengine_us.model_api import *
from policyengine_us.tools.social_security.data_year_projection import (
    projection_basis,
)


class social_security_retirement_projection_assumed_claim_age(Variable):
    value_type = bool
    entity = Person
    definition_period = YEAR
    label = "Social Security retirement projection assumed a claim age"
    documentation = "Whether the data-year projection had no supplied claim age and assumed the cohort's statutory full retirement age, or its data-year age if younger. False unless gov.simulation.project_reported_social_security_retirement is true."

    def formula(person, period, parameters):
        if not parameters(
            period
        ).gov.simulation.project_reported_social_security_retirement:
            return np.zeros(person.count, dtype=bool)
        return projection_basis(person, period)["assumed_claim_age"]
