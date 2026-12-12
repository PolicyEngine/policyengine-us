from policyengine_us.model_api import *


class fl_tca_has_verified_pregnancy_work_restriction(Variable):
    value_type = bool
    entity = Person
    label = "Has a verified pregnancy work restriction for Florida TCA"
    definition_period = MONTH
    documentation = (
        "Florida DCF has verified that a licensed physician ordered a "
        "restriction from work activities during this pregnancy."
    )
    reference = (
        "https://www.flsenate.gov/Laws/Statutes/2025/414.095",
        "https://ffic.myflfamilies.com/manual/1410.pdf#page=61",
    )
    defined_for = StateCode.FL

    def formula(person, period, parameters):
        # A verified order applies to the months supplied for that pregnancy.
        return person.filled_array(False)
