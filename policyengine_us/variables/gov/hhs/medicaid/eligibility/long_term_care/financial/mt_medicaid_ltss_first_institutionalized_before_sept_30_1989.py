from policyengine_us.model_api import *


class mt_medicaid_ltss_first_institutionalized_before_sept_30_1989(Variable):
    value_type = bool
    entity = Person
    label = "Montana Medicaid LTSS continuous stay begun before Sept. 30, 1989"
    definition_period = MONTH
    default_value = False
    documentation = (
        "Whether the Montana institutionalized spouse's current continuous "
        "period of institutionalization began before September 30, 1989 "
        "(42 U.S.C. § 1396r-5(c)(1)(A) note, governing over ARM "
        "37.82.1331(1)(a),(2)'s October 1, 1989 cutoff; see "
        "us-mt:medicaid-ltss-csra-pre-mcca-cutoff). When True, federal MCCA "
        "CSRA rules do not apply (CSRA = $0 and only the applicant's own "
        "countable resources are tested against the $2,000 limit). Resets to "
        "False in unspecified months."
    )
    reference = (
        "https://uscode.house.gov/us/usc/t42/s1396r-5/",
        "https://rules.mt.gov/gateway/RuleNo.asp?RN=37%2E82%2E1331",
    )

    def formula(person, period, parameters):
        return False
