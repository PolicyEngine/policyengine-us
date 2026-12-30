from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.medicaid.eligibility.categories.worker_buy_in._worker_budget import (
    kansas_plan,
    parent_amount,
    spouse_info,
)


class ks_medicaid_worker_premium_plan_size(Variable):
    entity = Person
    value_type = int
    label = "Kansas Working Healthy premium assistance plan size"
    definition_period = MONTH
    documentation = (
        "KEESM 2664.1 and 2664.5 include the parents of a working minor. "
        "Report the agency plan size if an exception to the usual "
        "long-term care or home and community-based rules applies. For a "
        "three-person plan above the exemption, supply the official "
        "premium using medicaid_worker_buy_in_agency_charge."
    )
    reference = (
        "https://khap.kdhe.ks.gov/KEESM/July_2026_Output/2000/2600/2664-Working-Healthy.htm",
        "https://khap.kdhe.ks.gov/KEESM/July_2026_Output/7000/7400-Standards-for-Budgetary-Requirements.htm#7430.4-Standards-in-the-Working-Healthy-Program",
    )
    defined_for = StateCode.KS

    def formula(person, period, parameters):
        spouse, married = spouse_info(person, period)
        minor, included = kansas_plan(person, period, parameters, married)
        parents = parent_amount(person, period.this_year, included.astype(int))
        partner = married & included[spouse]
        return 1 + where(minor, parents, partner)
