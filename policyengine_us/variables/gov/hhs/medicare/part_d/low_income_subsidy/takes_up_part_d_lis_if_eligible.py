from policyengine_us.model_api import *


class takes_up_part_d_lis_if_eligible(Variable):
    value_type = bool
    entity = Person
    label = (
        "Whether an eligible person enrolls in the Medicare Part D low-income subsidy"
    )
    documentation = (
        "Whether a person who qualifies through the means tests or the "
        "Medicare Savings Program eligibility proxy takes up the subsidy. "
        "Reported Medicare Savings Program participation, full-benefit "
        "Medicaid enrollment, Supplemental Security Income receipt, and "
        "prior-year deeming carryover qualify automatically. The proxy "
        "carries into the next year only if this flag is true in the year "
        "of the July through December eligibility. Payment requires "
        "enrollment in a Part D plan (medicare_part_d_enrolled). "
        "part_d_lis_enrolled describes when CMS enrolls subsidy-eligible "
        "people who don't choose a plan and the exception for qualifying "
        "covered retirees (42 CFR 423.34(d)). The flag defaults to true. "
        "Microdata can set a take-up rate."
    )
    definition_period = YEAR
    default_value = True
    reference = (
        "https://www.govinfo.gov/content/pkg/CFR-2025-title42-vol3/pdf/CFR-2025-title42-vol3-part423-subpartP.pdf#page=3",
        # PDF pages 1-2
        "https://www.govinfo.gov/content/pkg/CFR-2025-title42-vol3/pdf/CFR-2025-title42-vol3-sec423-34.pdf#page=1",
    )
