from policyengine_us.model_api import *


class nv_medicaid_ltss_first_institutionalized_before_oct_1989(Variable):
    value_type = bool
    entity = Person
    label = "Nevada institutional stay began before September 30, 1989"
    definition_period = MONTH
    default_value = False
    documentation = (
        "Indicates that a married Nevada institutional Medicaid applicant's "
        "continuous period of institutionalization began prior to September "
        "30, 1989. Under 42 USC 1396r-5 effective-date rules and Nevada "
        "Medical Assistance Manual F-115.2, modern spousal-impoverishment "
        "combined-resource attribution and CSRA rules do not apply; only "
        "the applicant's own countable resources are tested against the "
        "$2,000 individual limit. Defaults to False each month."
    )
    reference = (
        "https://www.govinfo.gov/content/pkg/USCODE-2024-title42/html/USCODE-2024-title42-chap7-subchapXIX-sec1396r-5.htm",
        "https://www.dss.nv.gov/siteassets/dwss.nv.gov/content/medical/mam/f-100-long-term-care-services-ada-8.2025.pdf",
    )

    def formula(person, period, parameters):
        # A formula stops a one-month historical flag from carrying into later months.
        return False
