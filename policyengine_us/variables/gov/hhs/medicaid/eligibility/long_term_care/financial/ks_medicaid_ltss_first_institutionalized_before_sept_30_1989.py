from policyengine_us.model_api import *


class ks_medicaid_ltss_first_institutionalized_before_sept_30_1989(Variable):
    value_type = bool
    entity = Person
    label = "Kansas continuous institutional stay began before September 30, 1989"
    definition_period = MONTH
    default_value = False
    documentation = (
        "True when a Kansas Medicaid LTSS applicant's first continuous period "
        "of institutionalization began before September 30, 1989 "
        "(K.A.R. 129-6-106(k)(4); 42 U.S.C. § 1396r-5(c)(1)(A)), exempting "
        "the couple from spousal-impoverishment CSRA attribution and testing "
        "only the applicant's own resources against the $2,000 individual "
        "limit. A monthly formula resets this flag to False in unspecified "
        "months."
    )
    reference = (
        "https://www.law.cornell.edu/regulations/kansas/K-A-R-129-6-106",
        "https://www.law.cornell.edu/uscode/text/42/1396r-5",
    )

    def formula(person, period, parameters):
        return False
