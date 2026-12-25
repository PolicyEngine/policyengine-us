from policyengine_us.model_api import *


class nj_medicaid_ltss_pre_october_1989_institutionalization(Variable):
    value_type = bool
    entity = Person
    label = (
        "New Jersey Medicaid LTSS institutionalization began before September 30, 1989"
    )
    definition_period = MONTH
    default_value = False
    documentation = (
        "Flags a New Jersey institutionalized spouse whose continuous period "
        "of institutionalization began before September 30, 1989. Under "
        "N.J.A.C. 10:71-4.8(a), MCCA community spouse resource allowance "
        "rules apply only to continuous periods beginning on or after "
        "September 30, 1989; pre-September 30, 1989 stays receive no CSRA."
    )
    reference = (
        "https://www.law.cornell.edu/regulations/new-jersey/N-J-A-C-10-71-4-8",
    )
