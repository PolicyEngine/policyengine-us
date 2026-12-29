from policyengine_us.model_api import *


class part_d_lis_reported_first_deemed_month(Variable):
    value_type = int
    entity = Person
    definition_period = YEAR
    label = "Reported first month of deemed eligibility for Medicare Extra Help"
    documentation = (
        "Provide the first month of a known determination for this year, "
        "from 1 through 12. Leave it at zero to infer the start from coverage "
        "and payment records for this person."
    )
    reference = "https://www.law.cornell.edu/cfr/text/42/423.773#c_2"

    def formula(person, period, parameters):
        return 0
