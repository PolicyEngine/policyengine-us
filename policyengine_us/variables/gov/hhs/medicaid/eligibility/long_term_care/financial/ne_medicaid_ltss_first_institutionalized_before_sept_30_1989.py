from policyengine_us.model_api import *


class ne_medicaid_ltss_first_institutionalized_before_sept_30_1989(Variable):
    value_type = bool
    entity = Person
    label = "Nebraska continuous institutional stay began before September 30, 1989"
    definition_period = MONTH
    default_value = False
    documentation = (
        "True when a Nebraska Medicaid LTSS applicant's continuous period of "
        "institutionalization began before September 30, 1989 "
        "(42 U.S.C. § 1396r-5(c)(1)(A)), exempting the couple from "
        "spousal-impoverishment CSRA attribution and testing only the "
        "applicant's own resources against Nebraska's $4,000 individual "
        "resource limit (477 Neb. Admin. Code ch. 26 § 003.03). A monthly "
        "formula resets this flag to False in unspecified months."
    )
    reference = (
        "https://www.law.cornell.edu/uscode/text/42/1396r-5",
        "https://www.law.cornell.edu/regulations/nebraska/477-Neb-Admin-Code-ch-26-SS-003",
    )

    def formula(person, period, parameters):
        return False
