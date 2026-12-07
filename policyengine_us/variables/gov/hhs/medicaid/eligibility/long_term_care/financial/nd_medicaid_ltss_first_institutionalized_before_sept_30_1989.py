from policyengine_us.model_api import *


class nd_medicaid_ltss_first_institutionalized_before_sept_30_1989(Variable):
    value_type = bool
    entity = Person
    label = "North Dakota Medicaid LTSS continuous stay begun before Sept. 30, 1989"
    definition_period = MONTH
    default_value = False
    documentation = (
        "Whether the North Dakota institutionalized spouse's current "
        "continuous period of institutionalization began before September 30, "
        "1989 (42 U.S.C. § 1396r-5 note; N.D. Admin. Code § 75-02-02.1-24). "
        "When True, federal MCCA CSRA rules do not apply (CSRA = $0 and only "
        "the applicant's own countable assets are tested against the $3,000 "
        "one-person limit). Resets to False in unspecified months."
    )
    reference = (
        "https://uscode.house.gov/us/usc/t42/s1396r-5/",
        "https://ndlegis.gov/information/acdata/pdf/75-02-02.1.pdf",
    )

    def formula(person, period, parameters):
        return False
