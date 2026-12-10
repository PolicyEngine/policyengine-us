from policyengine_us.model_api import *


class sd_medicaid_ltss_first_institutionalized_before_oct_1989(Variable):
    value_type = bool
    entity = Person
    label = "South Dakota institutional stay began before September 30, 1989"
    definition_period = MONTH
    default_value = False
    documentation = (
        "Indicates that a married South Dakota institutional Medicaid "
        "applicant's continuous period of institutionalization began prior "
        "to September 30, 1989 without a 30-day break. Under 42 USC "
        "1396r-5 effective-date rules (P.L. 100-360 § 303(g)(1)(B)) and "
        "ARSD 67:46:05:42(4), modern spousal-impoverishment combined-"
        "resource attribution and CSRA rules do not apply; only the "
        "applicant's own countable resources are tested against the $2,000 "
        "individual resource limit. Defaults to False each month."
    )
    reference = (
        "https://www.govinfo.gov/content/pkg/USCODE-2024-title42/html/USCODE-2024-title42-chap7-subchapXIX-sec1396r-5.htm",
        "https://sdlegislature.gov/Rules/Administrative/67:46:05:42",
    )

    def formula(person, period, parameters):
        # A formula stops a one-month historical flag from carrying into later months.
        return False
