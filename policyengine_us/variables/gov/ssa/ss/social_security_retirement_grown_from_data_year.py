from policyengine_us.model_api import *
from policyengine_us.tools.social_security.data_year_projection import (
    projection_basis,
)


class social_security_retirement_grown_from_data_year(Variable):
    value_type = bool
    entity = Person
    definition_period = YEAR
    label = "Social Security retirement benefit is grown from its data year by the average retired-worker benefit"
    documentation = (
        "Whether social_security_retirement starts from "
        "social_security_retirement_grown: a record on the reported route "
        "with a positive data-year amount from a data year no later than the "
        "scoring year that the data-year projection does not project (a "
        "survivor, dependent or disability benefit in the scoring year, an "
        "age under 62 in the data year or the scoring year, "
        "an eligibility year before 1983, a record linked to another worker "
        "or with a supplied eligibility or computation year, or a supplied "
        "claim age the projection cannot use). False for a record with a "
        "survivor, dependent or disability benefit in the data year, which a "
        "year file stores without a data-year amount, on the reported route. "
        "False unless "
        "gov.simulation.project_reported_social_security_retirement is true, "
        "and for every record where a final override is stored for the "
        "period. Neither a dataset nor a household situation may store it."
    )

    def formula(person, period, parameters):
        if not parameters(
            period
        ).gov.simulation.project_reported_social_security_retirement:
            return np.zeros(person.count, dtype=bool)
        return projection_basis(person, period)["grown"]
