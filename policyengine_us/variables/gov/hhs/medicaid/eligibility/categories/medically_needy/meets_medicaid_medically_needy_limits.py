from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.tax_unit_fpg import fpg
from policyengine_us.variables.gov.hhs.medicaid.income._couple_standard import (
    couple_budget_total,
    spouses_split_by_facility,
)
from policyengine_us.variables.gov.ssa.ssi.eligibility.income._annual_input import (
    annual_input,
)
from policyengine_us.variables.gov.ssa.ssi.eligibility.income._monthly_input import (
    monthly_input,
)
from policyengine_us.variables.gov.hhs.medicaid.income.deemed.from_ineligible_parent._medicaid_parental_deeming import (
    medicaid_parental_deeming_children,
    medicaid_parental_deeming_parents,
    va_deeming_child_count,
    va_deeming_parent_rows,
    va_parent_total,
)


class meets_medicaid_medically_needy_limits(Variable):
    value_type = bool
    entity = Person
    label = "Meets aged, blind or disabled Medicaid medically needy limits"
    documentation = (
        "First-pass Medicaid medically needy/spenddown eligibility. This "
        "models aged, blind, and disabled people in states with a medically "
        "needy pathway for their category; applies state income and asset "
        "limits; and subtracts modeled medical expenses from countable income. "
        "It does not model non-ABD medically needy groups, state budget-period "
        "timing, anticipated-expense rules, or state-specific spenddown "
        "administration beyond the annual expense proxy."
    )
    definition_period = YEAR
    reference = (
        "https://www.ecfr.gov/current/title-42/chapter-IV/subchapter-C/part-435/subpart-D",
        "https://www.ecfr.gov/current/title-42/section-435.602#p-435.602(a)(2)(i)",
        "https://www.ecfr.gov/current/title-42/section-435.831#p-435.831(d)",
        "https://www.ecfr.gov/current/title-42/section-435.845#p-435.845(a)",
        "https://www.ecfr.gov/current/title-20/section-416.1202#p-416.1202(b)",
        # Virginia M0530.300-301, PDF pages 83-85.
        "https://www.dmas.virginia.gov/media/mghpujpo/m05-1-1-26.pdf#page=83",
    )

    def formula(person, period, parameters):
        expenses = person("medicaid_medically_needy_medical_expenses", period)
        return meets_limits(person, period, parameters, expenses)


def ny_resource_limit(person, period, parameters, couple):
    """SSL § 366(2)(a)(4), (7): round each annual standard up separately."""
    gov = parameters(period).gov
    rate = gov.states.ny.hhs.medicaid.resource_rate
    if not rate:
        return None
    mn = gov.hhs.medicaid.eligibility.categories.medically_needy
    geography = person.household("state_group_str", period)
    guideline = fpg(where(couple, 2, 1), geography, period, parameters)
    # Suppress floating-point noise at exact dollars before each ceiling.
    income = np.ceil(np.round(guideline * mn.limit.income.fpg_rate.NY, 8))
    return np.ceil(np.round(income * rate, 8))


def resource_cents(resources):
    # Recover each stored cent before summing across people.
    return np.rint(resources.astype(np.float64) * 100)


def meets_limits(person, period, parameters, medical_expenses):
    in_category = person("is_in_medicaid_medically_needy_category", period)
    is_aged_blind_or_disabled = person("is_ssi_aged_blind_disabled", period)
    # SSI countable income, with the interest and dividends SSI excludes
    # where the state counts them.
    personal_income = person(
        "medicaid_medically_needy_ssi_countable_income_monthly", period
    )
    state = person.household("state_code_str", period)
    # SSI financial responsibility rules (42 CFR 435.602): the unit is
    # the individual or the married couple, plus parents for a child,
    # not the tax filing unit.
    marital_unit = person.marital_unit
    parental_expense_share = person("medicaid_parental_medical_expense_share", period)
    uses_couple_standard = person(
        "medicaid_medically_needy_uses_couple_standard", period
    )
    # 42 CFR 435.831(d) also deducts a spouse's expenses when the spouse's
    # income is not counted, unless a facility splits the couple. A
    # couple's totals leave out an unrelated member of a default marital
    # unit, whose income ssi_countable_income also leaves out, and that
    # member's own budget leaves out the couple.
    expenses = where(
        spouses_split_by_facility(person, period),
        medical_expenses,
        couple_budget_total(person, period, medical_expenses),
    )
    unit_income = personal_income + person(
        "medicaid_medically_needy_income_from_spouse", period
    )
    income = (
        where(
            uses_couple_standard,
            couple_budget_total(person, period, unit_income),
            unit_income,
        )
        - expenses
        - where(
            uses_couple_standard,
            couple_budget_total(person, period, parental_expense_share),
            parental_expense_share,
        )
    )
    ma = parameters(period).gov.hhs.medicaid
    mn = ma.eligibility.categories.medically_needy
    own_resources = person("ssi_countable_resources", period)
    # Most states use SSI parental resource deeming (20 CFR 416.1202(b)).
    deemed = person("ssi_resources_deemed_from_ineligible_parent", period.first_month)
    if (
        np.any(state == "VA")
        and monthly_input(
            person,
            period.first_month,
            "ssi_resources_deemed_from_ineligible_parent",
        )
        is None
        and annual_input(person, period, "ssi_resources_deemed_from_ineligible_parent")
        is None
    ):
        va_deemed = _va_parental_resources(
            person, period, parameters, state, own_resources
        )
        deemed = where(state == "VA", va_deemed, deemed)
    assets = marital_unit.sum(own_resources + deemed)
    is_joint = marital_unit.nb_persons() == 2
    income_limit = person("medicaid_medically_needy_income_limit", period)
    asset_limit = where(
        is_joint,
        mn.limit.assets.couple[state],
        mn.limit.assets.individual[state],
    )
    in_ny = state == "NY"
    if in_ny.any():
        ny_limit = ny_resource_limit(person, period, parameters, is_joint)
        if ny_limit is not None:
            cents = marital_unit.sum(
                resource_cents(own_resources) + resource_cents(deemed)
            )
            assets = where(in_ny, cents / 100, assets)
            asset_limit = where(in_ny, ny_limit, asset_limit)
    under_limits = (income <= income_limit) & (assets <= asset_limit)
    return is_aged_blind_or_disabled & in_category & under_limits


def _va_parental_resources(person, period, parameters, state, own_resources):
    """M0530.301: divide excess resources among the parents' eligible children."""
    children = (state == "VA") & medicaid_parental_deeming_children(
        person, period, state
    )
    deemed = np.zeros(person.count)
    if not np.any(children):
        return deemed

    parents = medicaid_parental_deeming_parents(
        person, period, parameters, state, children
    )
    rows = va_deeming_parent_rows(person, period, parents, children)
    resources = person("ssi_resources_for_deeming", period.first_month)
    limits = parameters(
        period
    ).gov.hhs.medicaid.eligibility.categories.medically_needy.limit.assets
    individual = limits.individual[state]
    allowance = where(np.all(rows >= 0, axis=1), limits.couple[state], individual)
    excess = max_(0, va_parent_total(rows, resources) - allowance)
    # If a child fails the resource test, keep the disqualifying amount
    # and divide the excess again among the remaining children.
    marital_unit = person.marital_unit
    child_limit = where(
        marital_unit.nb_persons() == 2, limits.couple[state], individual
    )
    active = children
    for _ in range(int(np.max(person.household.nb_persons()))):
        count = va_deeming_child_count(rows, active)
        deemed = where(active, excess / max_(1, count), deemed)
        remaining = active & (marital_unit.sum(own_resources + deemed) <= child_limit)
        if not np.any(remaining) or np.array_equal(active, remaining):
            break
        active = remaining
    return deemed
