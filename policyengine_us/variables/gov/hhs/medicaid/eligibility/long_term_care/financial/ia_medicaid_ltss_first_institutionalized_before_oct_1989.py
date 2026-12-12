from policyengine_us.model_api import *


class ia_medicaid_ltss_first_institutionalized_before_oct_1989(Variable):
    value_type = bool
    entity = Person
    label = "Iowa institutional stay began before September 30, 1989"
    definition_period = MONTH
    default_value = False
    documentation = (
        "Indicates that a married Iowa institutional Medicaid applicant's "
        "continuous period of institutionalization began prior to September "
        "30, 1989. Under 42 USC 1396r-5 effective-date rules and Iowa Admin. "
        "Code r. 441-75.82(4)(b) (current 2026 IAC Ch. 75), modern spousal-impoverishment combined-resource "
        "attribution and CSRA rules do not apply; only the applicant's own "
        "countable resources are tested against the $2,000 individual limit. "
        "Defaults to False each month."
    )
    reference = (
        "https://www.govinfo.gov/content/pkg/USCODE-2024-title42/html/USCODE-2024-title42-chap7-subchapXIX-sec1396r-5.htm",
        "https://www.legis.iowa.gov/docs/iac/chapter/09-02-2026.441.75.pdf",
    )

    def formula(person, period, parameters):
        # A formula stops a one-month historical flag from carrying into later months.
        return False
