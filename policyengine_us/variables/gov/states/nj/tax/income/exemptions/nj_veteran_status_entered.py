from policyengine_us.model_api import *


class nj_veteran_status_entered(Variable):
    value_type = bool
    entity = Person
    label = "Veteran status entered for New Jersey's veteran exemption"
    definition_period = YEAR
    documentation = (
        "Whether this person's situation includes a non-null is_veteran "
        "answer for this year, before missing answers are filled."
    )
    # N.J.S.A. 54A:3-1(b)(7).
    reference = "https://pub.njleg.gov/bills/2018/PL19/146_.HTM"

    def formula(person, period, parameters):
        # An input-only flag could carry an earlier answer into this year.
        return person.filled_array(False)
