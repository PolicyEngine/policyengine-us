from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.nj.njdhs.wfnj.income._deeming import (
    deeming_pairs,
)


class nj_wfnj_deeming_parent(Variable):
    value_type = bool
    entity = Person
    label = "New Jersey WFNJ parent or spouse whose income is deemed because they aren't in the assistance unit"
    definition_period = MONTH
    defined_for = StateCode.NJ
    reference = "https://nj.gov/humanservices/notices/documents/rules-and-regulations/NJAC%2010_90%20WORK%20FIRST%20NEW%20JERSEY%20PROGRAM.PDF#page=109"  # N.J.A.C. 10:90-3.12(a) and (d)

    def formula(person, period, parameters):
        deeming = person.filled_array(False)
        deeming[deeming_pairs(person, period)[:, 1]] = True
        return deeming
