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
        "Also false for a mixed record, one with a survivor, dependent or "
        "disability benefit in the scoring year, or in the data year where "
        "the dataset holds it (a reported amount, a final override, a stored "
        "benefit base or a calculated source): its retirement amount "
        "identifies no own-worker PIA, so it stays on the reported route. So "
        "does a record with a data year and no data-year amount. A record "
        "with a data-year amount that the projection does not cover grows "
        "by the average retired-worker benefit instead "
        "(social_security_retirement_grown_from_data_year). False for "
        "every record where a final override is stored for the period "
        "(social_security_retirement_base, or social_security_retirement "
        "beside its reported twin), which pays as stored; such an override "
        "raises beside any data-year input. Neither a dataset nor a "
        "household situation may store it."
    )

    def formula(person, period, parameters):
        if not parameters(
            period
        ).gov.simulation.project_reported_social_security_retirement:
            return np.zeros(person.count, dtype=bool)
        return projection_basis(person, period)["modeled"]
