from policyengine_us.model_api import *
from policyengine_us.tools.social_security.stage1_gate import projection_on
from policyengine_us.tools.social_security.data_year_projection import (
    project_reported_retirement,
)


class social_security_retirement_data_year_pia(Variable):
    value_type = float
    entity = Person
    definition_period = YEAR
    # A monthly amount: a month's value is the year's, not a twelfth of it.
    quantity_type = STOCK
    label = "Social Security retirement data-year PIA equivalent"
    unit = USD
    documentation = "Monthly primary insurance amount at the record's data-year eligibility cohort, before COLAs, implied by the data-year reported amount and claiming factor. The amount is read as twelve full months at the data year's benefit level, so a record whose entitlement began during the data year, or whose benefits the earnings test withheld, gets a value below its PIA. Zero for records outside the data-year projection. Its formula returns zero unless gov.simulation.project_reported_social_security_retirement is true; a stored value is returned as stored."
    reference = (
        "https://www.law.cornell.edu/uscode/text/42/415#a_1_B",
        "https://www.law.cornell.edu/uscode/text/42/402#q",
    )

    def formula(person, period, parameters):
        if not projection_on(parameters, period):
            return np.zeros(person.count)
        return project_reported_retirement(person, period, parameters)[1]
