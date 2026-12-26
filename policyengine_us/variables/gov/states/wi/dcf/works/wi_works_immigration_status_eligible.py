from policyengine_us.model_api import *


class wi_works_immigration_status_eligible(Variable):
    value_type = bool
    entity = Person
    label = "Immigration status qualifies for Wisconsin Works"
    definition_period = YEAR
    documentation = (
        "Citizens, qualified noncitizens and people authorized to work by "
        "status qualify by default. Supply the Wisconsin determination for "
        "other categories, including U.S. nationals and individual permits."
    )
    reference = (
        "https://docs.legis.wisconsin.gov/code/admin_code/dcf/101_199/101/09/2/c"
    )

    def formula(person, period, parameters):
        status = person("immigration_status", period)
        p = parameters(period).gov.dhs.immigration
        # DCF 101.09(2)(c)14 also covers lawful residents authorized to work.
        return person("is_citizen_or_legal_immigrant", period) | np.isin(
            status.decode_to_str(), p.work_authorized_status
        )
