from policyengine_us.model_api import *


class in_ccdf_has_nontraditional_care(Variable):
    value_type = bool
    entity = Person
    label = "Child has evening or weekend care under Indiana CCDF"
    documentation = (
        "Whether a school-age child is in care for more than ten hours a week "
        "outside Monday through Friday, 6 a.m. to 6 p.m. Such a child takes the "
        "School Age Other rate in every month."
    )
    definition_period = MONTH
    defined_for = StateCode.IN
    reference = (
        "https://www.in.gov/fssa/carefinder/files/CCDF-Policy-Manual.pdf#page=42",
        "https://www.in.gov/fssa/carefinder/files/CCDF-Provider-Manual.pdf#page=15",
    )

    # Core carries an entry without a formula into later months, but only until
    # another household enters one. Every month without an entry starts blank.
    def formula(person, period, parameters):
        return np.zeros(person.count, dtype=bool)
