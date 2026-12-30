from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.medicaid.eligibility.long_term_care.financial.medicaid_ltss_home_equity_eligible import (
    state_home_equity_limit,
)


class is_medicaid_long_term_care_home_equity_eligible(Variable):
    value_type = bool
    entity = Person
    label = "Medicaid long-term care home equity eligible"
    definition_period = YEAR
    reference = (
        "https://www.congress.gov/bill/119th-congress/house-bill/1/text",
        "https://fhb.hhs.texas.gov/sites/default/files/documents/mepd-26-2.pdf#page=465",
        "https://regulations.delaware.gov/api/AdminCode/title16/20000/61c317a6-5b56-4745-83ff-60107295dd03#page=17",
        "https://www.medicaid.gov/medicaid/spa/downloads/WY-26-0004.pdf",
    )
    documentation = (
        "Annual January snapshot. From 2026 apply the Texas, Delaware and "
        "Wyoming elections to non-agricultural homes. Other states retain "
        "the federal maximum. Use the monthly screen for midyear changes."
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.hhs.medicaid.eligibility.long_term_care
        receives_long_term_care = person(
            "receives_medicaid_long_term_care_services", period
        )
        home_is_agricultural = person("home_is_on_agricultural_land", period)
        family_exception = person("medicaid_home_equity_limit_family_exception", period)
        home_equity = person("home_equity", period)
        limit = p.home_equity.limit
        if period.start.year >= 2026:
            state = person.household("state_code", period)
            limit = state_home_equity_limit(state, p, annual=True)
            exempt = person(
                "medicaid_ltss_grandfathered_pre_2006_home_equity", period.first_month
            ) | person("medicaid_ltss_home_equity_hardship_waiver", period.first_month)
            limit = where(exempt, np.inf, limit)
        home_equity_limit = where(
            home_is_agricultural,
            p.home_equity.agricultural_limit,
            limit,
        )
        return (
            ~receives_long_term_care
            | family_exception
            | (home_equity <= home_equity_limit)
        )
