from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.medicaid.eligibility.categories.is_pa_ssp_only_for_medicaid import (
    pa_ssp_only_gross_income_eligible,
)
from policyengine_us.variables.gov.hhs.medicaid.eligibility.categories.medically_needy.is_pa_spouse_within_medically_needy_limits import (
    pa_spouse_within_medically_needy_limits,
)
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
from policyengine_us.variables.gov.states.de.dss.poc.de_poc_countable_income import (
    reported,
)
from policyengine_us.variables.gov.states.pa.dhs.ssp._pa_ssp_spouse_is_individual_all_year import (
    pa_ssp_spouse_is_individual_all_year,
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
        "administration beyond the annual expense proxy. In Illinois an entered "
        "ssi_countable_income replaces the state's own income count for that "
        "person and their spouse."
    )
    definition_period = YEAR
    reference = (
        "https://www.ecfr.gov/current/title-42/chapter-IV/subchapter-C/part-435/subpart-D",
        "https://www.ecfr.gov/current/title-42/section-435.602#p-435.602(a)(2)(i)",
        "https://www.ecfr.gov/current/title-42/section-435.602#p-435.602(a)(2)(iii)",
        "https://www.ecfr.gov/current/title-42/section-435.831#p-435.831(d)",
        "https://www.ecfr.gov/current/title-42/section-435.845#p-435.845(a)",
        "http://services.dpw.state.pa.us/oimpolicymanuals/ma/361_MNO_Deductions/361_5_Medical_Expense_Deductions.htm",
        "https://www.ecfr.gov/current/title-20/section-416.1202#p-416.1202(b)",
        "https://www.law.cornell.edu/regulations/illinois/Ill-Admin-Code-tit-89-SS-120.10",
        "https://www.law.cornell.edu/regulations/illinois/Ill-Admin-Code-tit-89-SS-120.20",
        "https://www.law.cornell.edu/regulations/illinois/Ill-Admin-Code-tit-89-SS-120.60",
        "https://legislature.maine.gov/statutes/22/title22sec3174-AA.html",
        # Virginia M0530.300-301, PDF pages 83-85.
        "https://www.dmas.virginia.gov/media/mghpujpo/m05-1-1-26.pdf#page=83",
    )

    def formula(person, period, parameters):
        expenses = person("medicaid_medically_needy_medical_expenses", period)
        return meets_limits(person, period, parameters, expenses)


def meets_limits(
    person,
    period,
    parameters,
    medical_expenses,
    premium_removed=None,
    couple_only=False,
):
    """premium_removed: the Part B premium already taken out of medical_expenses.

    couple_only leaves out the one-person tests of a Pennsylvania couple that a
    care home separates.
    """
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
    # Illinois tests the same MANG(AABD) income before and after
    # spenddown. Its count already includes any spouse income. A
    # supplied annual SSI amount is used as given.
    if np.any(state == "IL"):
        entered = marital_unit.any(reported(person, "ssi_countable_income", period))
        unit_income = where(
            (state == "IL") & ~entered,
            person("medicaid_optional_senior_or_disabled_countable_income", period),
            unit_income,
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
    # Totals are stored as float32, so round their sum to cents. The SSI
    # parental share is an equal division with no rounding rule (SI
    # 01330.200 B, 416.1202(b)(1)), so compare it with the remaining limit.
    own_assets = round_to_cents(marital_unit.sum(own_resources))
    parental_share = marital_unit.sum(deemed)
    is_joint = marital_unit.nb_persons() == 2
    income_limit = person("medicaid_medically_needy_income_limit", period)
    asset_limit = where(
        is_joint,
        mn.limit.assets.couple[state],
        mn.limit.assets.individual[state],
    )
    within_asset_limit = meets_limit_after_deeming(
        own_assets, parental_share, asset_limit
    )
    if np.any(state == "ME"):
        # 22 M.R.S. § 3174-AA(2) covers all Medicaid asset tests. As in
        # Maine's optional ABD test, modeled SSI resources are savings.
        me = parameters(period).gov.states.me.dhhs.medicaid.savings_exclusion
        exclusion = where(is_joint, me.couple, me.individual)
        # A total at the limit fails, so compare whole cents, with the share.
        remaining = max_(round_to_cents(own_assets + parental_share) - exclusion, 0)
        within_asset_limit = where(
            state == "ME", remaining < asset_limit, within_asset_limit
        )

    couple_passes = (income <= income_limit) & within_asset_limit
    if couple_only:
        return is_aged_blind_or_disabled & in_category & couple_passes

    # From the month after a Pennsylvania couple stops living together
    # because of a care home, each spouse is tested as one person (42 CFR
    # 435.602(a)(2)(iii)). The couple test stays for the months before. It
    # also stays where only the other spouse's medical costs decide. A
    # spouse who is "held legally responsible" for them may deduct them
    # (MA Handbook 361.51), and no entry says who is, unless each spouse's
    # deductible costs are entered in
    # medicaid_medically_needy_medical_expenses. For that spouse a pass on
    # the couple's income in the supplement group or Healthy Horizons
    # stays too: those groups don't deduct costs, so only this one can say
    # yes by law.
    def one_person_test(spouse_costs):
        return np.logical_or.reduce(
            [
                pa_spouse_within_medically_needy_limits(
                    person, month, parameters, spouse_costs, premium_removed
                )
                for month in period.get_subperiods(MONTH)
            ]
        )

    spouse_costs_decide = one_person_test(spouse_costs=True)
    own_test = (
        any_month(person, period, ["is_pa_spouse_within_medically_needy_limits"])
        if premium_removed is None
        else one_person_test(spouse_costs=False)
    )
    couple_test_counts = spouse_costs_decide | (
        ~pa_ssp_spouse_is_individual_all_year(person, period)
    )
    if np.any(spouse_costs_decide):
        couple_passes = couple_passes | (
            spouse_costs_decide
            & _pa_couple_passes_in_other_groups(person, period, parameters)
        )
    under_limits = (couple_passes & couple_test_counts) | own_test
    return is_aged_blind_or_disabled & in_category & under_limits


def _pa_couple_passes_in_other_groups(person, period, parameters):
    """Whether Pennsylvania's supplement-only group or Healthy Horizons takes a
    spouse on the couple's combined income and resources.

    After a move into a personal care home pa_ssp counts each spouse alone, so the
    supplement group has a couple's result only for spouses split by a
    domiciliary care home."""
    # A float32 residual at the combined standard is not a payment.
    supplement_payable = np.logical_or.reduce(
        [
            np.round(person("pa_ssp", month), 2) > 0
            for month in period.get_subperiods(MONTH)
        ]
    )
    supplement = supplement_payable & pa_ssp_only_gross_income_eligible(
        person, period, parameters
    )
    healthy_horizons = person(
        "is_optional_senior_or_disabled_income_eligible", period
    ) & person("is_optional_senior_or_disabled_asset_eligible", period)
    return supplement | healthy_horizons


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
    excess = max_(0, round_to_cents(va_parent_total(rows, resources)) - allowance)
    # If a child fails the resource test, keep the disqualifying amount
    # and divide the excess again among the remaining children.
    marital_unit = person.marital_unit
    child_limit = where(
        marital_unit.nb_persons() == 2, limits.couple[state], individual
    )
    own_total = round_to_cents(marital_unit.sum(own_resources))
    active = children
    for _ in range(int(np.max(person.household.nb_persons()))):
        count = va_deeming_child_count(rows, active)
        # A binary remainder must not push a share past the exact amount.
        deemed = where(active, float32_at_most(excess / max_(1, count)), deemed)
        remaining = active & meets_limit_after_deeming(
            own_total, marital_unit.sum(deemed), child_limit
        )
        if not np.any(remaining) or np.array_equal(active, remaining):
            break
        active = remaining
    return deemed
