from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.tax_unit_fpg import fpg
from policyengine_us.variables.gov.states.de.dhss.tanf.eligibility.de_tanf_is_assistance_unit_member import (
    counted_child_support,
    family_ties,
    is_unit_member,
    on_ssi,
    own_total,
)
from policyengine_us.variables.gov.states.de.dss.poc.de_poc_countable_income import (
    reported,
)
from policyengine_us.variables.household.demographic.person._parent_links import (
    has_parent_ids,
    linked_child_count,
)

PARENT_PAYMENTS = [
    "workers_compensation",
    "disability_benefits",
]


def _parent_payments(person, period, parameters, counts):
    """Count a parent's payments and deem a stepparent's excess income."""
    year = period.this_year
    child = person("de_tanf_is_dependent_child", period)
    adult = ~child & ~person("is_grandparent_raising_grandchild", year)
    # A grandparent's own-child count may refer to the grown parent.
    grown = linked_child_count(person, year, ~child)
    # Use the return's filers only for children without parent IDs.
    unlinked_child = child & ~has_parent_ids(person, year)
    parent = adult & (
        (linked_child_count(person, year, child) > 0)
        | (
            person.spm_unit.any(unlinked_child)
            & (person("own_children_in_household", year) > grown)
        )
        | (
            person("is_tax_unit_head_or_spouse", year)
            & person.tax_unit.any(unlinked_child)
            & ~(reported(person, "is_parent", year) & ~person("is_parent", year))
            & ~(
                reported(person, "own_children_in_household", year)
                & (person("own_children_in_household", year) <= grown)
            )
        )
    )
    # A total entered on another return can blank this person's total (Core #810).
    military = where(
        reported(person, "military_retirement_income", year),
        person("military_retirement_income", year),
        person("military_retirement_pay", year)
        + person("military_retirement_pay_survivors", year),
    )
    annual = np.sum(
        [person(name, year) for name in PARENT_PAYMENTS] + [military],
        axis=0,
        dtype=np.float64,
    )
    # An entered monthly total already covers that month's payments.
    # Even a zero removes the month from the remaining allocation.
    remaining = np.round(annual * 100)
    blanks = np.full(person.count, MONTHS_IN_YEAR, dtype=int)
    for month in year.get_subperiods(MONTH):
        entered = reported(person, "tanf_gross_unearned_income", month)
        if np.any(entered):
            total = person("tanf_gross_unearned_income", month).astype(np.float64)
            remaining -= where(entered, np.round(total * 100), 0)
            blanks -= entered
    # The caller uses only the reported totals when all months are filled.
    monthly = np.round(max_(remaining, 0) / max_(blanks, 1)) / 100
    payments = where(parent & counts, monthly, 0)
    # DSSM 4005.3 deems income even when the stepparent is outside the unit.
    _, _, paired_with_parent = family_ties(
        person, period, person("age_in_month", period)
    )
    step = (
        adult
        & ~parent
        & person.marital_unit.any(parent & counts)
        & ~person.marital_unit.any(paired_with_parent)
    )
    if not np.any(step & (monthly > 0)):
        return payments
    p = parameters(period).gov.states.de.dhss.tanf.income
    size = np.ones(person.count, dtype=int)
    published = p.standard_of_need_amount.calc(size)
    state = person.household("state_group_str", year)
    guideline = fpg(size, state, year, parameters) / MONTHS_IN_YEAR
    need = where(published > 0, published, guideline * p.standard_of_need)
    deemed = max_(monthly - need, 0)
    return where(step & ~on_ssi(person, period), deemed, payments)


class de_tanf_gross_unearned_income(Variable):
    value_type = float
    dtype = np.float64
    entity = Person
    label = "Delaware TANF gross unearned income per person"
    unit = USD
    definition_period = MONTH
    defined_for = StateCode.DE
    # DSSM 4006(4) and the State Plan's section on computing the benefit
    reference = (
        "https://regulations.delaware.gov/api/AdminCode/title16/4000/e3ad16a9-edc5-4935-a97b-fb9e2ca33b12#page=7",
        # DSSM 4004.1 (disability pay) and 4005 (workers' compensation and pensions)
        "https://archive.regulations.delaware.gov/AdminCode/title16/Department%20of%20Health%20and%20Social%20Services/Division%20of%20Social%20Services/Delaware%20Social%20Services%20Manual/4000.pdf#page=5",
        "https://archive.regulations.delaware.gov/AdminCode/title16/Department%20of%20Health%20and%20Social%20Services/Division%20of%20Social%20Services/Delaware%20Social%20Services%20Manual/4000.pdf#page=7",
        "https://archive.regulations.delaware.gov/AdminCode/title16/Department%20of%20Health%20and%20Social%20Services/Division%20of%20Social%20Services/Delaware%20Social%20Services%20Manual/4000.pdf#page=10",
        "https://dhss.delaware.gov/wp-content/uploads/sites/2/2026/10/TANF-State-Plan-2026-2029.pdf#page=14",
    )

    def formula(person, period, parameters):
        # DSSM 4006(4) leaves out an SSI recipient's income, and the State Plan
        # uses the income "for the assistance unit".
        counts = is_unit_member(person, period, parameters)
        # Support that a parent on SSI receives for a child in the unit counts
        # (DSSM 4005.1).
        support = counted_child_support(person, period, counts)
        total = own_total(person, "tanf_gross_unearned_income", period, parameters)
        income = where(counts, total, support)
        if period.start >= (2011, 10, 1):
            complete = reported(person, "tanf_gross_unearned_income", period)
            payments = _parent_payments(person, period, parameters, counts)
            income = income + where(complete, 0, payments)
        return income
