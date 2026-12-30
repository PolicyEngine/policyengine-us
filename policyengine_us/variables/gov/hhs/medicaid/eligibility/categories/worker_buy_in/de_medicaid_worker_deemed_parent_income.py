from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.medicaid.eligibility.categories.worker_buy_in._worker_amounts import (
    worker_value,
)
from policyengine_us.variables.gov.ssa.ssi.eligibility.resources.deemed.ssi_resources_deemed_from_ineligible_parent import (
    _ssi_parental_resource_pool,
)
from policyengine_us.variables.gov.ssa.ssi.eligibility.income._apply_ssi_exclusions import (
    _apply_ssi_exclusions_monthly,
)


class de_medicaid_worker_deemed_parent_income(Variable):
    entity = Person
    value_type = float
    unit = USD
    label = "Delaware MWD income deemed from parents"
    definition_period = MONTH
    documentation = (
        "DSSM 17910 substitutes the MWD standards for individual and couple "
        "SSI rates when allocating parental income. Supply a case-specific "
        "deemed amount for atypical parental exclusions or allocations."
    )
    reference = (
        "https://regulations.delaware.gov/api/AdminCode/title16/17000/086180de-8207-4668-98f2-e9f0407e3518#page=11",
        "https://www.law.cornell.edu/cfr/text/20/416.1165",
    )
    defined_for = StateCode.DE

    def formula(person, period, parameters):
        p = parameters(period).gov.hhs.medicaid.eligibility.categories.worker_buy_in.DE
        applying = person("de_medicaid_worker_applying", period)
        minor = (person("monthly_age", period) < p.minor_age) & applying
        if not minor.any():
            return 0
        earned = max_(
            worker_value(person, period, parameters, "medicaid_worker_buy_in_earnings"),
            0,
        )
        other = max_(
            worker_value(
                person, period, parameters, "medicaid_worker_buy_in_unearned_income"
            ),
            0,
        )
        # The SSI pool helper groups co-resident parents and stepparents,
        # including when they file on different returns.
        year = period.this_year
        wages, count, pool = _ssi_parental_resource_pool(person, year, earned)
        unearned, _, _ = _ssi_parental_resource_pool(person, year, other)
        single, couple = p.income_dollars
        eligible_child = minor & (count > 0)
        siblings = person("is_ssi_ineligible_child", period) & ~applying
        siblings &= ~person("ssi_receives_public_income_maintenance", period)
        allocation = max_(couple - single - earned - other, 0)
        allowance = np.bincount(pool, weights=siblings * allocation)[pool]
        wages = max_(wages - max_(allowance - unearned, 0), 0)
        unearned = max_(unearned - allowance, 0)
        net = _apply_ssi_exclusions_monthly(wages, unearned, parameters, period)
        remaining = max_(net - where(count > 1, couple, single), 0)
        children = np.bincount(pool, weights=eligible_child)[pool]
        return where(eligible_child, remaining / max_(children, 1), 0)
