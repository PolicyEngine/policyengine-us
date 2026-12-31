from policyengine_us.model_api import *
from policyengine_us.tools.social_security.stage1_gate import projection_on
from policyengine_us.tools.social_security.data_year_projection import (
    projection_basis,
)


class social_security_retirement_grown_from_data_year(Variable):
    value_type = bool
    entity = Person
    definition_period = YEAR
    label = "Social Security retirement benefit grows from its data year"
    documentation = (
        "Whether the retirement base uses social_security_retirement_grown. "
        "With the switch on, a reported record outside the projection grows "
        "if it has a positive data-year amount from the scoring year or "
        "earlier and no survivor, dependent or disability amount in the "
        "data year where the simulation holds it. The formula returns false "
        "with the switch off."
    )

    def formula(person, period, parameters):
        if not projection_on(parameters, period):
            return np.zeros(person.count, dtype=bool)
        return projection_basis(person, period)["grown"]
