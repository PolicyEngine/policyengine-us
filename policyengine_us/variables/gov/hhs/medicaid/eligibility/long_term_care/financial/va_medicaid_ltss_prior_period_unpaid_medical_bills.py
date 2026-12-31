from policyengine_us.model_api import *


class va_medicaid_ltss_prior_period_unpaid_medical_bills(Variable):
    value_type = float
    entity = Person
    label = "Virginia Medicaid LTSS qualifying prior-period unpaid medical bills"
    unit = USD
    definition_period = MONTH
    default_value = 0
    documentation = (
        "Qualifying unpaid medical bills for which the applicant retains current "
        "liability from a period prior to the current retroactive and prospective "
        "budget periods (12VAC30-110-1080(2); excludes bad debt written off by "
        "the provider). When projected institutional care expenses at the "
        "Medicaid per diem rate are less than the individual's spenddown "
        "liability, Virginia requires combining these qualifying prior-period "
        "bills with projected institutional care expenses. Month-scoped without "
        "carry-forward across unspecified months."
    )
    reference = (
        "https://law.lis.virginia.gov/admincode/title12/agency30/chapter110/section1080/",
        "https://www.dmas.virginia.gov/media/hvka3cem/chapter-m14-long-term-care.pdf#page=204",
    )
