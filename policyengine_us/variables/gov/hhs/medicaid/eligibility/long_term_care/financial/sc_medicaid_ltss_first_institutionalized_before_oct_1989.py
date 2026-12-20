from policyengine_us.model_api import *


class sc_medicaid_ltss_first_institutionalized_before_oct_1989(Variable):
    value_type = bool
    entity = Person
    label = "South Carolina institutional stay began before September 30, 1989"
    definition_period = MONTH
    default_value = False
    documentation = (
        "Indicates that a married South Carolina institutional Medicaid "
        "applicant's continuous period of institutionalization began prior "
        "to September 30, 1989. Under 42 USC 1396r-5 effective-date rules "
        "(P.L. 100-360 § 303(g)(1)(B)), modern spousal-impoverishment "
        "combined-resource attribution and CSRA rules do not apply; only "
        "the applicant's own countable resources are tested against the "
        "$2,000 individual limit. Defaults to False each month."
    )
    reference = "https://www.govinfo.gov/content/pkg/USCODE-2024-title42/html/USCODE-2024-title42-chap7-subchapXIX-sec1396r-5.htm"

    def formula(person, period, parameters):
        # A formula stops a one-month historical flag from carrying into later months.
        return False
