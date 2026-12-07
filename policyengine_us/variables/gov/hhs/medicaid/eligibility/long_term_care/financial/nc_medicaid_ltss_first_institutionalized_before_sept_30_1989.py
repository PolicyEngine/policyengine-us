from policyengine_us.model_api import *


class nc_medicaid_ltss_first_institutionalized_before_sept_30_1989(Variable):
    value_type = bool
    entity = Person
    label = (
        "North Carolina continuous institutional stay began before September 30, 1989"
    )
    definition_period = MONTH
    default_value = False
    documentation = (
        "True when a North Carolina Medicaid LTSS applicant's continuous "
        "period of institutionalization began before September 30, 1989 "
        "(42 U.S.C. § 1396r-5(c)(1)(A), governing over NC DHHS MA-2231 "
        "Section I.1.c's October 1, 1989 cutoff per conflict "
        "us-nc:medicaid-ltss-mcca-effective-date), exempting the couple from "
        "spousal-impoverishment CSRA attribution and testing only the "
        "applicant's own resources against the $2,000 individual reserve "
        "limit. A monthly formula resets this flag to False in unspecified "
        "months."
    )
    reference = (
        "https://www.law.cornell.edu/uscode/text/42/1396r-5",
        "https://policies.ncdhhs.gov/wp-content/uploads/MA-2231-CSRP-1.pdf",
    )

    def formula(person, period, parameters):
        return False
