from policyengine_us.model_api import *
from policyengine_us.tools.social_security_benefit_levers import (
    selected_reported_benefit,
)


class social_security_retirement_base(Variable):
    value_type = float
    entity = Person
    definition_period = YEAR
    unit = USD
    label = "Selected Social Security retirement benefit base"

    def formula(person, period, parameters):
        base = selected_reported_benefit(person, period, "retirement")
        if not parameters(
            period
        ).gov.simulation.project_reported_social_security_retirement:
            return base
        return where(
            person("social_security_retirement_projected_from_data_year", period),
            person("social_security_retirement_projected", period),
            base,
        )
