from policyengine_us.model_api import *
from policyengine_us.tools.social_security.data_year_projection import (
    projection_basis,
)


class social_security_retirement_projected_from_data_year(Variable):
    value_type = bool
    entity = Person
    definition_period = YEAR
    label = "Social Security retirement benefit is projected from its data year"
    documentation = (
        "Whether social_security_retirement starts from "
        "social_security_retirement_projected. False unless "
        "gov.simulation.project_reported_social_security_retirement is true. "
        "Also false for a mixed record, one with any survivor, dependent or "
        "disability amount in the scoring year, or in the data year where the "
        "dataset holds it: its retirement amount identifies no own-worker PIA, "
        "so it stays on the reported route."
    )

    def formula(person, period, parameters):
        if not parameters(
            period
        ).gov.simulation.project_reported_social_security_retirement:
            return np.zeros(person.count, dtype=bool)
        return projection_basis(person, period)["modeled"]
