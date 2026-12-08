from policyengine_us.model_api import *
from policyengine_us.tools.social_security.data_year_projection import (
    project_reported_retirement,
)


class social_security_retirement_projected(Variable):
    value_type = float
    entity = Person
    definition_period = YEAR
    label = "Social Security retirement benefit projected from its data year"
    unit = USD
    documentation = "Annual retirement benefit before COLA, across-the-board and payable-share levers, projected from the data-year reported amount by the benefit formula, COLAs and claiming factor. Zero for records outside the projection. Zero unless gov.simulation.project_reported_social_security_retirement is true."
    reference = (
        "https://www.law.cornell.edu/uscode/text/42/415#a_1_B",
        "https://www.law.cornell.edu/uscode/text/42/415#i",
        "https://www.law.cornell.edu/uscode/text/42/402#q",
        "https://www.law.cornell.edu/uscode/text/42/402#w",
        "https://www.law.cornell.edu/uscode/text/42/415#b_3",
        "https://www.law.cornell.edu/uscode/text/42/416#l",
    )

    def formula(person, period, parameters):
        if not parameters(
            period
        ).gov.simulation.project_reported_social_security_retirement:
            return np.zeros(person.count)
        return project_reported_retirement(person, period, parameters)[0]
