from policyengine_us.model_api import *
from policyengine_us.tools.social_security.data_year_projection import (
    check_data_year_inputs,
)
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
        # Records stored only in data-year form have no public amount for the
        # reported route to pay, so they must be projected or fail.
        data_year_only = check_data_year_inputs(person, period)
        if not parameters(
            period
        ).gov.simulation.project_reported_social_security_retirement:
            if np.any(data_year_only):
                raise ValueError(
                    "Records store a Social Security retirement amount only in "
                    "data-year form, which "
                    "gov.simulation.project_reported_social_security_retirement "
                    "must be true to pay."
                )
            return base
        projected = person(
            "social_security_retirement_projected_from_data_year", period
        )
        if np.any(data_year_only & ~projected):
            raise ValueError(
                "Records store a Social Security retirement amount only in "
                "data-year form, but the data-year projection does not cover "
                "them; store social_security_retirement for them instead."
            )
        return where(
            projected,
            person("social_security_retirement_projected", period),
            base,
        )
