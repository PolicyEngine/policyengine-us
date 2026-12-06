from policyengine_us.model_api import *


class md_medicaid_ltss_first_institutionalized_before_oct_1989(Variable):
    value_type = bool
    entity = Person
    label = "Maryland continuous institutional stay began before September 30, 1989"
    definition_period = MONTH
    default_value = False
    documentation = (
        "True when a Maryland Medicaid LTSS applicant's continuous period of "
        "institutionalization began before September 30, 1989 (COMAR "
        "10.09.24.10-1; 42 U.S.C. § 1396r-5 effective-date note), exempting "
        "the couple from CSRA attribution and testing only the applicant's "
        "own countable resources against the applicable individual limit "
        "($2,000 categorically needy Schedule MA-2A or $2,500 medically needy "
        "Schedule MA-2). A monthly formula resets this flag to False in "
        "unspecified months."
    )
    reference = (
        "https://dsd.maryland.gov/regulations/Pages/10.09.24.10-1.aspx",
        "https://www.law.cornell.edu/uscode/text/42/1396r-5",
    )

    def formula(person, period, parameters):
        return False
