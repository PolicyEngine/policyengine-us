from policyengine_us.model_api import *


class nh_medicaid_ltss_first_institutionalized_before_sept_30_1989(Variable):
    value_type = bool
    entity = Person
    definition_period = MONTH
    label = "New Hampshire Medicaid LTSS institutionalized continuously since before Sept. 30, 1989"
    documentation = "Whether the New Hampshire applicant began their current continuous period of institutionalization before September 30, 1989, making spousal impoverishment CSRA rules inapplicable under 42 U.S.C. § 1396r-5(c). Resets to False in any month not explicitly supplied."
    reference = "https://www.law.cornell.edu/uscode/text/42/1396r-5"
    default_value = False

    def formula(person, period, parameters):
        return False
