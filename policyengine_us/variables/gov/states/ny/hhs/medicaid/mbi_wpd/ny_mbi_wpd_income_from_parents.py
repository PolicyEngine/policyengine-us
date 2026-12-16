from policyengine_us.model_api import *
from policyengine_us.variables.gov.ssa.ssi.eligibility.resources.deemed.ssi_resources_deemed_from_ineligible_parent import (
    _ssi_parental_resource_pool,
)
from policyengine_us.variables.gov.states.ny.hhs.medicaid.mbi_wpd._ny_mbi_wpd_budget import (
    allocate,
    net_income,
    ssi_related,
)


class ny_mbi_wpd_income_from_parents(Variable):
    value_type = float
    entity = Person
    label = "New York MBI-WPD income deemed from parents"
    unit = USD
    definition_period = MONTH
    defined_for = StateCode.NY
    reference = (
        # PDF pages 135-138,155-159
        "https://www.health.ny.gov/health_care/medicaid/reference/mrg/income.pdf#page=135",
    )

    def formula(person, period, parameters):
        child = person("is_child", period.this_year)
        related = ssi_related(person, period)
        recipient = child & related
        if not recipient.any():
            return 0

        # C-1. Resolve co-resident parents and siblings using the same
        # relationships as the SSI resource test, even across tax units.
        def parent_total(values):
            total, _, _ = _ssi_parental_resource_pool(person, period, values)
            return total

        included = ~person("receives_ssi", period)
        earned, count, pool = _ssi_parental_resource_pool(
            person, period, included * person("ny_mbi_wpd_earned_income", period)
        )
        unearned = parent_total(included * person("ssi_unearned_income", period))
        child_amount = person("ny_mbi_wpd_child_allocation", period)
        siblings = np.bincount(pool, weights=child_amount)[pool]
        support = parent_total(
            included * max_(person("child_support_expense", period), 0)
        )
        earned, unearned = allocate(earned, unearned, support + siblings)
        # C-2. Deduct premiums and protect parents' own federal benefit rate.
        p = parameters(period).gov
        ssi = p.ssa.ssi
        premiums = parent_total(
            included * person("medicaid_eligibility_health_insurance_premiums", period)
        )
        budget = net_income(earned, unearned, ssi.income.exclusions) - premiums
        allowance = where(count > 1, ssi.amount.couple, ssi.amount.individual)
        mixed = (count > 1) & (parent_total(related.astype(float)) == 1)
        other_child = (
            np.bincount(pool, weights=(child & ~related).astype(float))[pool] > 0
        )
        supplement = p.states.ny.otda.ssp.amount.individual.LIVING_WITH_OTHERS
        allowance = allowance + where(mixed & other_child, supplement, 0)
        children = np.bincount(pool, weights=recipient.astype(float))[pool]
        return where(recipient, max_(budget - allowance, 0) / max_(children, 1), 0)
