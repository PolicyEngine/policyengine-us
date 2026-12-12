from policyengine_us.model_api import *
from policyengine_us.tools.social_security.stage1_gate import projection_on
from policyengine_us.tools.social_security.data_year_projection import (
    project_reported_retirement,
)


class social_security_retirement_projected(Variable):
    value_type = float
    entity = Person
    definition_period = YEAR
    label = "Social Security retirement benefit projected from its data year"
    unit = USD
    documentation = "Annual retirement benefit before COLA, across-the-board and payable-share levers, projected from the data-year reported amount by the benefit formula, COLAs and claiming factor. Zero for records outside the projection. Its formula returns zero unless gov.simulation.project_reported_social_security_retirement is true; a stored value is returned as stored."
    reference = (
        "https://www.law.cornell.edu/uscode/text/42/415#a_1_B",
        "https://www.law.cornell.edu/uscode/text/42/402#q",
        "https://www.law.cornell.edu/uscode/text/42/416#l",
    )

    def formula(person, period, parameters):
        if not projection_on(parameters, period):
            return np.zeros(person.count)
        return project_reported_retirement(person, period, parameters)[0]
