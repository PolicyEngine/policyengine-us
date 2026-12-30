from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.tax_unit_fpg import fpg


class medicaid_child_home_care_financially_eligible_monthly(Variable):
    value_type = bool
    entity = Person
    label = "Child meets Medicaid home care financial requirements this month"
    definition_period = MONTH
    reference = (
        "https://www.ecfr.gov/current/title-42/section-435.225",
        "https://hcopub.dhs.state.mn.us/epm/2_3_6_3.htm",
        "https://hcopub.dhs.state.mn.us/epm/2_3_3_3_1.htm",
        # Minnesota DHS-3461A, PDF pages 2 and 4.
        "https://edocs.dhs.state.mn.us/lfserver/Public/DHS-3461A-ENG#page=2",
    )
    documentation = (
        "Compare the reported child-only budget with the state institutional "
        "standards. Minnesota and Wisconsin disregard assets. New Hampshire "
        "uses its HC-CSD income determination and a separate resource test."
    )

    def formula_2026(person, period, parameters):
        year = period.this_year
        gov = parameters(period).gov
        p = gov.hhs.medicaid.eligibility.categories.child_home_care
        state = person.household("state_code_str", year)
        income = person("medicaid_child_home_care_monthly_income", year)
        resources = person("medicaid_child_home_care_resources", year)
        result = np.zeros(person.count, dtype=bool)
        for code in p.states:
            here = state == code
            if not here.any():
                continue
            rules = p[code]
            if code == "NH":
                passes = person("medicaid_child_home_care_nh_income_eligible", year)
            elif code == "MN":
                # EPM 2.3.3.3.1 applies the new MA-ABD guidelines on July 1.
                # DHS-3461A lists the monthly ceiling in whole dollars.
                prior = period.start.month < rules.poverty_update_month
                guideline = fpg(1, "CONTIGUOUS_US", period, parameters, year_lag=prior)
                limit = np.ceil(rules.poverty_rate * guideline / MONTHS_IN_YEAR)
                passes = (income >= 0) & (
                    (income <= limit)
                    | person("medicaid_child_home_care_mn_spenddown_met", year)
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
