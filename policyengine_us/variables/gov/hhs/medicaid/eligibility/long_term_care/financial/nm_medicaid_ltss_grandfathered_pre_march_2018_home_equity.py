from policyengine_us.model_api import *


class nm_medicaid_ltss_grandfathered_pre_march_2018_home_equity(Variable):
    value_type = bool
    entity = Person
    label = "New Mexico grandfathered pre-March 2018 LTSS home-equity limit"
    definition_period = MONTH
    default_value = False
    documentation = (
        "Caller-supplied indicator that a continuing New Mexico Medicaid LTSS "
        "beneficiary was already eligible for and receiving Medicaid LTSS "
        "coverage on February 28, 2018 and therefore remains grandfathered "
        "under New Mexico's prior $858,000 home-equity limit pursuant to "
        "CMS-approved State Plan Amendment NM-18-0001 (TN 18-0001, approved "
        "May 11, 2018, effective March 1, 2018, lowering the limit for new "
        "applicants to the indexed 42 USC 1396p(f)(1)(B)-(C) federal minimum "
        "while grandfathering pre-March 1, 2018 beneficiaries at the prior "
        "$858,000 limit without continued indexing). Applies only to "
        "continuing determinations "
        "(medicaid_ltss_is_initial_eligibility_determination=False). Defaults "
        "to False."
    )
    reference = (
        "https://www.medicaid.gov/State-resource-center/Medicaid-State-Plan-Amendments/Downloads/NM/NM-18-001.pdf#page=2",
        "https://www.srca.nm.gov/parts/title08/08.200.0510.html",
    )
