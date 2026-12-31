from policyengine_us.model_api import *


class nd_tanf_minor_caretaker_denied_living_apart(Variable):
    value_type = bool
    entity = Person
    label = "Minor caretaker denied permission to live apart for North Dakota TANF"
    documentation = (
        "The state determined that this minor caretaker living without an adult "
        "does not qualify for an exception to the living arrangement requirement. "
        "The denial counts only for the months in which it is entered, and only "
        "for a minor who counts as a caretaker: see nd_tanf_is_caretaker. "
        "Leave blank for an unknown decision. Report approval with "
        "nd_tanf_minor_caretaker_may_live_apart."
    )
    definition_period = MONTH
    defined_for = StateCode.ND
    reference = "https://ndlegis.gov/information/acdata/pdf/75-02-01.2.pdf#page=24"

    def formula(person, period, parameters):
        # A decision for one month need not apply to the next.
        return person.filled_array(False)
