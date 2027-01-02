from policyengine_us.model_api import *


class ak_atap_received_benefits_person(Variable):
    value_type = bool
    entity = Person
    label = "Individual received Alaska ATAP benefits"
    definition_period = MONTH
    reference = "https://www.akleg.gov/basis/aac.asp?media=print&secStart=7.45.480&secEnd=7.45.480"
    documentation = (
        "Supply individual monthly payment history when unit receipt does not "
        "describe everyone. By default, reported unit receipt applies to "
        "individuals who can qualify for the work incentive."
    )

    def formula(person, period, parameters):
        return person.spm_unit("receives_tanf", period) & person(
            "ak_atap_work_incentive_eligible_person", period
        )
