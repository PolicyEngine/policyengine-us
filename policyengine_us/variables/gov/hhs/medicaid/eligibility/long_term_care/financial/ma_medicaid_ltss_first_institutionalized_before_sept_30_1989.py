from policyengine_us.model_api import *


class ma_medicaid_ltss_first_institutionalized_before_sept_30_1989(Variable):
    value_type = bool
    entity = Person
    definition_period = MONTH
    label = "Massachusetts Medicaid LTSS first institutionalized before Sept. 30, 1989"
    documentation = (
        "Whether a married Massachusetts institutional applicant began their "
        "continuous period of institutionalization before September 30, 1989 "
        "(42 U.S.C. § 1396r-5(c)(1)(A)), making federal MCCA CSRA asset "
        "assessment inapplicable."
    )
    reference = (
        "https://www.law.cornell.edu/uscode/text/42/1396r-5",
        "https://www.law.cornell.edu/regulations/massachusetts/130-CMR-520-016",
    )
    default_value = False

    def formula(person, period, parameters):
        return False
