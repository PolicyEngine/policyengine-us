from policyengine_us.model_api import *


class acp_pell_grant(Variable):
    value_type = float
    entity = Person
    label = "Pell Grant that counts for the Affordable Connectivity Program"
    documentation = (
        "A Pell Grant qualifies the household in the award year it is for. "
        "Award years run from July 1 to June 30."
    )
    definition_period = YEAR
    unit = USD
    reference = (
        "https://uscode.house.gov/us/usc/t47/s1752/#a_6_C",
        "https://www.law.cornell.edu/cfr/text/34/600.2",
    )

    def formula(person, period, parameters):
        too_late = person("pell_grant_started_after_acp_ended", period)
        return where(too_late, 0, person("pell_grant", period))
