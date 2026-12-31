from policyengine_us.model_api import *


class in_ccdf_has_part_time_voucher(Variable):
    value_type = bool
    entity = Person
    label = "Child has a part-time Indiana CCDF voucher"
    documentation = (
        "Indiana issues a part-time voucher, for two days of care a week, only "
        "when a parent asks for one, and pays half of the full-time subsidy for "
        "it. Unless this is entered, the model assumes a full-time voucher, "
        "however many days of care are entered."
    )
    definition_period = MONTH
    defined_for = StateCode.IN
    reference = (
        "https://www.in.gov/fssa/carefinder/files/CCDF-Policy-Manual.pdf#page=36",
        "https://www.in.gov/fssa/carefinder/files/CCDF-Provider-Manual.pdf#page=11",
    )

    # Core carries an entry without a formula into later months, but only until
    # another household enters one. Every month without an entry starts blank.
    def formula(person, period, parameters):
        return np.zeros(person.count, dtype=bool)
