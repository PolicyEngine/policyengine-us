from policyengine_us.model_api import *


class wy_medicaid_ltss_first_institutionalized_before_oct_1989(Variable):
    value_type = bool
    entity = Person
    label = "Wyoming institutional stay began before September 30, 1989"
    definition_period = MONTH
    default_value = False
    documentation = (
        "Indicates that a married Wyoming institutional Medicaid applicant's "
        "continuous period of institutionalization began prior to September "
        "30, 1989. Under 42 USC 1396r-5 effective-date rules (Pub. L. 100-360 "
        "§ 303(g)) and Wyoming State Plan Attachment 2.6-A Supplement 13, "
        "modern spousal-impoverishment combined-resource attribution and CSRA "
        "rules do not apply; only the applicant's own countable resources are "
        "tested against the $2,000 individual limit. Defaults to False each "
        "month."
    )
    reference = (
        "https://www.govinfo.gov/content/pkg/USCODE-2024-title42/html/USCODE-2024-title42-chap7-subchapXIX-sec1396r-5.htm",
        "https://health.wyo.gov/wp-content/uploads/2025/03/2-Supplement-13-to-Attachment-2.6-A.pdf",
    )

    def formula(person, period, parameters):
        return False
