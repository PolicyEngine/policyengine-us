from policyengine_us.model_api import *


class il_medicaid_ltss_first_institutionalized_before_sept_30_1989(Variable):
    value_type = bool
    entity = Person
    label = (
        "Illinois first continuous institutionalization began before September 30, 1989"
    )
    definition_period = MONTH
    default_value = False
    documentation = "Whether an Illinois married applicant's first continuous period of institutionalization began prior to September 30, 1989 (pre-MCCA spousal impoverishment exclusion under 42 U.S.C. § 1396r-5(c)(1)(A)). Resets to False in unspecified months."
    reference = "https://www.law.cornell.edu/uscode/text/42/1396r-5"

    def formula(person, period, parameters):
        return False
