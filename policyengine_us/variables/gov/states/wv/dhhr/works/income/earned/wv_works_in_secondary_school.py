from policyengine_us.model_api import *

IN_SCHOOL = 1
NOT_IN_SCHOOL = 2


def in_secondary_school(person, period):
    """Monthly enrollment where it was entered, and annual enrollment elsewhere."""
    monthly = person("wv_works_in_secondary_school", period)
    annual = person("is_in_secondary_school", period.this_year)
    return where(monthly == IN_SCHOOL, True, annual & (monthly != NOT_IN_SCHOOL))


class wv_works_in_secondary_school(Variable):
    value_type = int
    entity = Person
    label = "Enrolled in secondary school or an equivalent program for WV WORKS"
    definition_period = MONTH
    reference = "https://bfa.wv.gov/media/40020/download?inline#page=583"
    documentation = (
        "Enter 1 when the person is in school in the month and 2 when the person "
        "is not. 0 means not entered, so annual school enrollment applies. Supply "
        "monthly values when the person starts or leaves school during the year."
    )
    defined_for = StateCode.WV

    def formula(person, period, parameters):
        # Once anyone in a run has an entry for a month, everyone without one
        # reads 0 there (policyengine-core#810), so 0 cannot mean "no". The
        # formula stops a one-month entry from carrying into later months.
        return 0
