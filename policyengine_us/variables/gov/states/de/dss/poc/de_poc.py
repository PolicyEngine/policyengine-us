from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.de.dss.poc.de_poc_countable_income import (
    reported,
)
from policyengine_us.variables.household.demographic.person._parent_links import (
    has_parent_ids,
    is_parent_of_child_in_spm_unit,
)


class de_poc(Variable):
    value_type = float
    entity = SPMUnit
    unit = USD
    label = "Delaware Purchase of Care benefit amount"
    definition_period = MONTH
    defined_for = "de_poc_eligible"
    reference = (
        # PDF pages 30, 39 (DSSM 11004.7.2 and 11006.3–11006.4).
        "https://regulations.delaware.gov/api/AdminCode/title16/11000/d4a60754-55cf-4996-beda-0fc4138caea4#page=30",
        "https://www.mychildde.org/purchase-of-care-billing-guidance-for-june-2024/",
        "https://mychildde.org/wp-content/uploads/4.15.26-ACF-118-CCDF-FFY-2025-2027-For-Delaware.pdf#page=58",
        "https://web.archive.org/web/20260614012446/https://dhss.delaware.gov/dss/childcr/",
    )

    def formula(spm_unit, period, parameters):
        copay = spm_unit("de_poc_copay", period)
        payment, _ = de_poc_amounts(spm_unit, period, parameters)
        return max_(payment - copay, 0)


def de_poc_amounts(spm_unit, period, parameters):
    """Return the scheduled payment and the amount covering bills, before fees."""
    p = parameters(period).gov.states.de.dss.poc
    full_rate = p.rates.pays_above_provider_charge
    person = spm_unit.members
    year = period.this_year
    weekly_rate = person("de_poc_maximum_weekly_benefit", period)
    rate = weekly_rate.astype(np.float64) * WEEKS_IN_YEAR / MONTHS_IN_YEAR
    eligible = person("de_poc_eligible_child", period)
    dfs_case = spm_unit.any(person("de_poc_has_active_dfs_referral", period))
    referred = person("de_poc_dfs_referred_child", period)
    ordinary_eligible = (
        eligible
        & person.spm_unit("de_poc_income_eligible", period)
        & person.spm_unit("de_poc_activity_eligible", period)
    )
    paid = where(spm_unit.project(dfs_case), referred | ordinary_eligible, rate > 0)
    if full_rate:
        eligible = eligible | (rate > 0)

    # Round annual inputs separately before adding. A negative zero or a
    # computed share leaves the child's bill unknown, a reported zero is free.
    expenses = person("pre_subsidy_childcare_expenses", year)
    entered = reported(person, "pre_subsidy_childcare_expenses", year)
    entered = entered & ~((expenses == 0) & np.signbit(expenses))
    cents = np.rint(max_(expenses.astype(np.float64), 0) * 100)
    total = spm_unit("spm_unit_pre_subsidy_childcare_expenses", year)
    total_cents = np.rint(total.astype(np.float64) * 100)
    age = person("age_in_month", period)
    hours = person("childcare_hours_per_day", year)
    weekly_hours = person("childcare_hours_per_week", year)
    in_care = (hours > 0) | (weekly_hours > 0)
    own_children = person("own_children_in_household", year)
    missing = eligible & ~entered
    attending = missing & in_care
    child = eligible | (
        (age < p.age_threshold.disabled_child)
        & ~person("is_tax_unit_head_or_spouse", year)
        & (own_children == 0)
    )
    if full_rate:
        dependent = person("is_tax_unit_dependent", year)
        incapable = person("is_incapable_of_self_care", year)
        # A dependent who is disabled and in care, or unable to care for
        # themselves, reports a charge for their own care.
        own_care = (in_care & (incapable | person("is_disabled", year))) | (
            incapable & (own_children == 0)
        )
        # Only a parent whom the unpriced child names may carry its bill.
        linked = is_parent_of_child_in_spm_unit(
            person, year, attending & has_parent_ids(person, year)
        )
        family_bill = (
            dependent
            & ~eligible
            & (age >= p.age_threshold.child)
            & ~(incapable | in_care)
            & linked
        )
        child = (child | (dependent & own_care)) & ~family_bill
    assigned = spm_unit.sum(where(child & entered, cents, 0))
    balance = max_(total_cents - assigned, 0)
    has_hours = spm_unit.any(attending)
    if full_rate:
        # A reported share fills in missing hours. Positive hours already
        # establish attendance, and a reported zero rules out this inference.
        sharer = (
            reported(person, "shares_childcare_bill", year)
            & person("shares_childcare_bill", year)
            & ~(
                reported(person, "childcare_hours_per_day", year)
                | reported(person, "childcare_hours_per_week", year)
            )
        )
        missing = where(
            spm_unit.project(has_hours), missing & (attending | sharer), missing
        )
    count = spm_unit.sum(missing)
    paid_missing = paid & missing
    share = balance * spm_unit.sum(paid_missing) / max_(count, 1)
    combined_rate = spm_unit.sum(where(paid_missing, rate, 0))
    monthly_cents = 100 * MONTHS_IN_YEAR
    pooled = min_(share / monthly_cents, combined_rate)
    billed = paid & entered & (cents > 0)
    individual = spm_unit.sum(where(billed, min_(cents / monthly_cents, rate), 0))
    covered = individual + pooled
    if not full_rate:
        family_cap = min_(total_cents / monthly_cents, spm_unit.sum(rate))
        payment = where(dfs_case, covered, family_cap)
        return payment, payment

    # With multiple unpriced children and no hours, preserve the capped
    # share. Otherwise a single cent establishes a bill for those in care.
    known = spm_unit.sum(where(billed, rate, 0))
    inferred = where(has_hours | (count == 1), combined_rate * (balance > 0), pooled)
    return known + inferred, covered
