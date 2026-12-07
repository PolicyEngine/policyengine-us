from policyengine_us.model_api import *


class ut_medicaid_ltss_first_institutionalized_before_sept_30_1989(Variable):
    value_type = bool
    entity = Person
    label = "Utah Medicaid LTSS continuous stay begun before Sept. 30, 1989"
    definition_period = MONTH
    default_value = False
    documentation = (
        "Whether the Utah institutionalized spouse's current continuous period "
        "of institutionalization began before September 30, 1989 (42 U.S.C. "
        "§ 1396r-5 note; Utah Admin. Code R414-305-6). When True, federal "
        "MCCA spousal-impoverishment CSRA rules do not apply (CSRA = $0 and "
        "only the applicant's own countable resources are tested against the "
        "$2,000 individual limit). Resets to False in unspecified months."
    )
    reference = (
        "https://uscode.house.gov/us/usc/t42/s1396r-5/",
        "https://adminrules.utah.gov/public/rule/R414-305/Current%20Rules",
    )

    def formula(person, period, parameters):
        return False
