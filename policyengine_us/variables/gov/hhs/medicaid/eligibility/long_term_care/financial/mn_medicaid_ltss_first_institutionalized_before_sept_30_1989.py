from policyengine_us.model_api import *


class mn_medicaid_ltss_first_institutionalized_before_sept_30_1989(Variable):
    value_type = bool
    entity = Person
    definition_period = MONTH
    label = "Minnesota Medicaid LTSS first institutionalized before Sept. 30, 1989"
    documentation = (
        "Whether a married Minnesota institutional applicant began their "
        "continuous period of institutionalization before September 30, 1989 "
        "(42 U.S.C. § 1396r-5(c)(1)(A)), making MCCA community spouse asset "
        "assessment inapplicable."
    )
    reference = (
        "https://www.law.cornell.edu/uscode/text/42/1396r-5",
        "https://www.revisor.mn.gov/statutes/cite/256B.059",
    )
    default_value = False

    def formula(person, period, parameters):
        return False
