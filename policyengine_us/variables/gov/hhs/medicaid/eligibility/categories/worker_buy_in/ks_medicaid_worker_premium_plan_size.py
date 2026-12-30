from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.medicaid.income._medicaid_parents import (
    medicaid_established_spouse_indices,
    medicaid_parent_indices,
)
from policyengine_us.variables.household.demographic.person._parent_links import (
    has_parent_ids,
    unlinked_parent,
)


class ks_medicaid_worker_premium_plan_size(Variable):
    entity = Person
    value_type = int
    label = "Kansas Working Healthy premium assistance plan size"
    definition_period = MONTH
    documentation = (
        "KEESM 2664.1 and 2664.5 include the parents of a working minor. "
        "Report the agency plan size when a parent or spouse receives "
        "long-term care or home and community-based services. For a "
        "three-person plan above the exemption, supply the official "
        "premium using medicaid_worker_buy_in_agency_charge."
    )
    reference = (
        "https://khap.kdhe.ks.gov/KEESM/July_2026_Output/2000/2600/2664-Working-Healthy.htm",
        "https://khap.kdhe.ks.gov/KEESM/July_2026_Output/7000/7400-Standards-for-Budgetary-Requirements.htm#7430.4-Standards-in-the-Working-Healthy-Program",
    )
    defined_for = StateCode.KS

    def formula(person, period, parameters):
        p = parameters(period).gov.hhs.medicaid.eligibility.categories.worker_buy_in.KS
        year = period.this_year
        minor = person("monthly_age", period) < p.minor_age
        married = medicaid_established_spouse_indices(person, year) >= 0
        first, second = medicaid_parent_indices(person, year)
        parents = (first >= 0).astype(int) + (second >= 0)
        adults = unlinked_parent(person, year)
        inferred = person.family.sum(adults) - adults
        count = where(has_parent_ids(person, year), parents, min_(inferred, 2))
        return 1 + where(minor, count, married.astype(int))
