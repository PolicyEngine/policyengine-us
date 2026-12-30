from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.tax_unit_fpg import fpg


class medicaid_child_home_care_financially_eligible(Variable):
    value_type = bool
    entity = Person
    label = "Child meets Medicaid home care financial requirements"
    definition_period = YEAR
    reference = "https://www.ecfr.gov/current/title-42/section-435.225"
    documentation = (
        "Compare the reported child-only budget with the state institutional "
        "standards. Minnesota and Wisconsin disregard assets. New Hampshire "
        "uses its HC-CSD income determination and a separate resource test."
    )

    def formula_2026(person, period, parameters):
        gov = parameters(period).gov
        p = gov.hhs.medicaid.eligibility.categories.child_home_care
        state = person.household("state_code_str", period)
        income = person("medicaid_child_home_care_monthly_income", period)
        resources = person("medicaid_child_home_care_resources", period)
        result = np.zeros(person.count, dtype=bool)
        for code in p.states:
            here = state == code
            if not here.any():
                continue
            rules = p[code]
            if code == "NH":
                passes = person("medicaid_child_home_care_nh_income_eligible", period)
            elif code == "MN":
                limit = rules.poverty_rate * fpg(1, "CONTIGUOUS_US", period, parameters)
                passes = (income >= 0) & (
                    (income * MONTHS_IN_YEAR <= limit)
                    | person("medicaid_child_home_care_mn_spenddown_met", period)
                )
            else:
                limit = gov.ssa.ssi.amount.individual * rules.ssi_rate
                under = (
                    income < limit if code in ("GA", "SC", "SD") else income <= limit
                )
                passes = (income >= 0) & under
            if code not in ("MN", "WI"):
                below = (
                    resources < rules.resource_limit
                    if code == "SD"
                    else resources <= rules.resource_limit
                )
                passes = passes & (resources >= 0) & below
            result |= here & passes
        return result
