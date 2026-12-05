from policyengine_us.model_api import *


class wv_medicaid_ltss_first_institutionalized_before_oct_1989(Variable):
    value_type = bool
    entity = Person
    label = (
        "West Virginia continuous institutional stay began before September 30, 1989"
    )
    definition_period = MONTH
    default_value = False
    documentation = (
        "True when a West Virginia Medicaid LTSS applicant's continuous "
        "period of institutionalization began before September 30, 1989 "
        "(42 U.S.C. § 1396r-5 effective-date note; WV IMM Chapter 24 § 24.8.1), "
        "exempting the couple from CSRA attribution and testing only the "
        "applicant's own countable resources against the $2,000 individual "
        "limit. A monthly formula resets this flag to False in unspecified "
        "months."
    )
    reference = (
        "https://bfa.wv.gov/media/40020/download?inline",
        "https://www.law.cornell.edu/uscode/text/42/1396r-5",
    )

    def formula(person, period, parameters):
        return False
