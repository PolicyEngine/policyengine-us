from policyengine_us.model_api import *


class nd_tanf_minor_caretaker_may_live_apart(Variable):
    value_type = bool
    entity = Person
    label = "May live without an adult as a minor caretaker for North Dakota TANF"
    documentation = (
        "Whether the state allows a parent or a pregnant woman under 18 to live "
        "without a parent, guardian or other adult relative: she has good cause, or "
        "lives in a supervised arrangement that the state approved. She then counts "
        "as the caretaker. Without this entry the model counts her need as a "
        "child's and doesn't deduct the support that she pays. An entry for one "
        "person sets everybody without an entry to false, so enter it for each "
        "person in the run."
    )
    definition_period = MONTH
    defined_for = StateCode.ND
    # N.D.A.C. 75-02-01.2-31(9) and (10), PDF page 24
    reference = "https://ndlegis.gov/information/acdata/pdf/75-02-01.2.pdf#page=24"

    def formula(person, period, parameters):
        # Without a formula, an entry would carry over to later months.
        return person.filled_array(False)
