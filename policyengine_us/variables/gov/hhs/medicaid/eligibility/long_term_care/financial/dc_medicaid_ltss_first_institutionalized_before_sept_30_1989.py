from policyengine_us.model_api import *


class dc_medicaid_ltss_first_institutionalized_before_sept_30_1989(Variable):
    value_type = bool
    entity = Person
    label = "District of Columbia Medicaid LTSS pre-September-30-1989 institutionalization flag"
    definition_period = MONTH
    default_value = False
    documentation = "Whether a District of Columbia institutionalized spouse began their first continuous period of institutionalization before September 30, 1989, outside federal MCCA spousal impoverishment under 42 U.S.C. § 1396r-5(c)(1)(A)."
    reference = "https://www.law.cornell.edu/uscode/text/42/1396r-5"

    def formula(person, period, parameters):
        return False
