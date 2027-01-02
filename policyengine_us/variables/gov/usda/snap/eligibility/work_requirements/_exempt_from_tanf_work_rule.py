from policyengine_us.model_api import *


def exempt_from_tanf_work_rule_by_age(person, period, parameters):
    """Whether the state's own rule exempts the person from TANF work by age.

    Such a person isn't subject to the TANF work rule, so 7 U.S.C.
    2015(d)(2)(A) and (o)(3)(D) don't take the person out of SNAP's time
    limit. A state without a file here keeps the assumption that the parent
    is subject to the rule and follows it.
    """
    p = parameters(period).gov.hhs.tanf.cash.work_rule_exempt_age
    state = person.household("state_code_str", period.this_year)
    age = person("age_in_month", period)
    exempt = np.zeros(person.count, dtype=bool)
    for code in p:
        exempt |= (state == code.upper()) & (age >= p[code])
    return exempt
