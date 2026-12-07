from policyengine_us.model_api import *


class la_medicaid_ltss_first_institutionalized_before_oct_1989(Variable):
    value_type = bool
    entity = Person
    label = "Louisiana continuous institutional stay began before September 30, 1989"
    definition_period = MONTH
    default_value = False
    documentation = (
        "True when a Louisiana Medicaid LTSS applicant's continuous period of "
        "institutionalization began before September 30, 1989 (LA Medicaid "
        "Eligibility Manual I-1661; 42 U.S.C. § 1396r-5 effective-date note), "
        "exempting the couple from spousal-impoverishment CSRA attribution "
        "and testing only the applicant's own resources against the $2,000 "
        "individual limit. A monthly formula resets this flag to False in "
        "unspecified months."
    )
    reference = (
        "https://ldh.la.gov/assets/medicaid/MedicaidEligibilityPolicy/I-1660.pdf",
        "https://www.law.cornell.edu/uscode/text/42/1396r-5",
    )

    def formula(person, period, parameters):
        return False
