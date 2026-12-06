from policyengine_us.model_api import *


class wi_works_immigration_status_eligible(Variable):
    value_type = bool
    entity = Person
    label = "Immigration status qualifies for Wisconsin Works"
    definition_period = YEAR
    documentation = (
        "The default uses modeled citizenship and federal qualified noncitizen "
        "categories. Supply Wisconsin's determination for other eligible "
        "categories, including U.S. nationals and lawfully residing noncitizens "
        "with work authorization."
    )
    reference = (
        "https://docs.legis.wisconsin.gov/code/admin_code/dcf/101_199/101/09/2/c"
    )

    def formula(person, period, parameters):
        return person("is_citizen_or_legal_immigrant", period)
