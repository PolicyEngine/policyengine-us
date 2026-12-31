from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.medicaid.eligibility.categories.transitional.medicaid_transitional_coverage_fraction import (
    transitional_months,
)
from policyengine_us.variables.household.demographic.person._parent_links import (
    household_member_indices,
    linked_child_count,
)


def family_spenddown_caretaker(person, period):
    """A claimed child must live with the filer. Parent links can span returns."""
    child = person("is_medicaid_dependent_child", period)
    named = linked_child_count(person, period, child) > 0
    unit = person.tax_unit.reference_entity.members_entity_id
    resident = np.zeros(person.count, dtype=bool)
    for member in household_member_indices(person):
        resident = resident | ((member >= 0) & child[member] & (unit[member] == unit))
    return named | (
        resident & person("is_medicaid_caretaker_of_dependent_child", period)
    )


class medicaid_family_medically_needy_coverage_months(Variable):
    value_type = int
    entity = Person
    label = "Months meeting the family Medicaid medically needy test"
    definition_period = YEAR
    documentation = (
        "Florida and Texas initial spenddown, before priority for other "
        "Medicaid categories. Count a month if coverage starts during it. "
        "An applicant meeting spenddown while pregnant keeps coverage "
        "through year end under the model's annual pregnancy status. "
        "Prior-year pregnancy coverage is not inferred from postpartum days."
    )
    reference = (
        "https://www.law.cornell.edu/cfr/text/42/435.301",
        "https://www.law.cornell.edu/cfr/text/42/435.310",
        "https://uscode.house.gov/us/usc/t42/s1396r-6/",
        # PDF pages 53-54
        "https://www.medicaid.gov/medicaid/spa/downloads/FL-25-0011.pdf#page=53",
        "https://www.law.cornell.edu/cfr/text/42/435.831",
        "https://www.medicaid.gov/federal-policy-guidance/downloads/sho21007.pdf#page=16",
        "https://www.law.cornell.edu/regulations/texas/1-Tex-Admin-Code-SS-366-827",
        "https://www.flsenate.gov/Laws/Statutes/2026/409.904",
    )

    def formula(person, period, parameters):
        return family_coverage(person, period, parameters)[0]


def family_coverage(person, period, parameters):
    """Return covered months and whether any Texas month qualified directly."""
    state = person.household("state_code_str", period)
    in_fl = state == "FL"
    in_tx = state == "TX"
    if not (in_fl | in_tx).any():
        return 0, False

    # Neither state requires parental deprivation for a covered
    # caretaker. Texas covers only children and pregnant applicants.
    groups = parameters(
        period
    ).gov.hhs.medicaid.eligibility.categories.medically_needy.categories
    parent = groups.parent[state].astype(bool) & family_spenddown_caretaker(
        person, period
    )
    family_months = transitional_months(person, period)
    no_tx_chip = in_tx & ~person("tx_medicaid_medically_needy_chip_eligible", period)
    pregnant = groups.pregnant[state].astype(bool) & person("is_pregnant", period)
    protected = np.zeros(state.shape, dtype=bool)
    direct = np.zeros(state.shape, dtype=bool)
    months = np.zeros(state.shape, dtype=int)
    for month in period.get_subperiods(MONTH):
        child = groups.child.child[state].astype(bool) & (
            person("age_in_month", month) < groups.child.age_limit[state]
        )
        florida = in_fl & person("fl_medicaid_family_medically_needy_eligible", month)
        texas = no_tx_chip & person(
            "tx_medicaid_family_medically_needy_eligible", month
        )
        qualifies = (
            (child | parent | pregnant)
            & (florida | texas)
            & (month.start.month > family_months)
        )
        # CMS assesses the initial budget, including its nonfinancial
        # criteria. A protected pregnancy month does not create a new budget.
        if in_tx.any():
            spenddown = person("tx_medicaid_family_medically_needy_spend_down", month)
            direct = direct | (texas & qualifies & ~protected & (spenddown == 0))
        # CMS SHO 21-007 Q9. A new spenddown is not required during
        # the rest of pregnancy and the protected postpartum period.
        protected = protected | (pregnant & qualifies)
        months = months + (qualifies | protected)
    return months, direct
