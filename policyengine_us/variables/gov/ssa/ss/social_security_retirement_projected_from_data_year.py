from policyengine_us.model_api import *
from policyengine_us.tools.social_security.stage1_gate import projection_on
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
        "social_security_retirement_projected. Its formula returns false unless "
        "gov.simulation.project_reported_social_security_retirement is true; a "
        "stored value is returned as stored. "
        "Also false for a mixed record, one with a reported survivor, "
        "dependent or disability amount, or a calculated source, in the "
        "scoring year, or a reported amount in the data year where the "
        "simulation holds that year's input: its retirement amount identifies "
        "no own-worker PIA, so it stays on the reported route. So does a "
        "record with a data year and no data-year amount."
    )

    def formula(person, period, parameters):
        if not projection_on(parameters, period):
            return np.zeros(person.count, dtype=bool)
        return projection_basis(person, period)["modeled"]
