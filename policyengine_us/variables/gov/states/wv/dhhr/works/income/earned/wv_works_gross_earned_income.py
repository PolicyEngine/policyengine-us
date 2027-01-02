from policyengine_us.model_api import *
from policyengine_us.tools.own_entries import reported
from policyengine_us.variables.gov.states.wv.dhhr.works.income.earned.wv_works_in_secondary_school import (
    in_secondary_school,
)
from policyengine_us.variables.household.demographic.person._parent_links import (
    PARENT_AGE_GAP,
    has_parent_ids,
    linked_child_count,
)


def _parents_farm_profit(person, period, parameters, gross_earned):
    year = period.this_year
    child = person("is_child", year)
    outside = child | person("is_grandparent_raising_grandchild", year)
    age = person("age", year)
    home, couple = person.spm_unit, person.marital_unit
    # The count may refer to a grown child who still lives at home.
    youngest_adult = home.min(where(child, np.inf, age))
    counted = (person("own_children_in_household", year) > 0) & (
        youngest_adult > age - PARENT_AGE_GAP
    )
    # Without IDs, rely on the return only if no adult outside the
    # filer's marriage is old enough to parent the youngest child.
    unnamed = person.tax_unit.any(child & ~has_parent_ids(person, year))
    youngest = home.min(where(child, age, np.inf))
    possible = ~child & (age >= youngest + PARENT_AGE_GAP)
    alone = possible & (home.sum(possible) == couple.sum(possible))
    parent = ~outside & (
        (linked_child_count(person, year, child) > 0)
        | counted
        | (person("is_tax_unit_head_or_spouse", year) & unnamed & alone)
    )
    # Manual 3.4.1.A includes a parent's legal spouse even on another return.
    member = parent | (~outside & person.marital_unit.any(parent))
    on_ssi = person("receives_ssi", period) | (person("ssi", period) > 0)

    sources = parameters(period).gov.hhs.tanf.cash.income.sources.earned
    listed = add(person, period, sources)
    name = "tanf_gross_earned_income"
    entered = reported(person, name, period)
    own_total = (np.abs(gross_earned - listed) >= 0.01) | (entered & (gross_earned > 0))
    # Manual 4.5.4.A.1 averages seasonal receipts over the year they cover.
    # Without wages, matching receipts (within $1) describe the same profit.
    annual = person("farm_operations_income", year).astype(np.float64)
    candidate = (
        member
        & ~on_ssi
        & entered
        & (annual > 0)
        & (person("employment_income_before_lsr", year) == 0)
    )
    average = np.zeros(person.count, dtype=bool)
    if np.any(candidate):
        receipts = np.zeros(person.count, dtype=np.float64)
        for month in year.get_subperiods(MONTH):
            amounts = person(name, month).astype(np.float64)
            receipts += where(reported(person, name, month), np.rint(amounts * 100), 0)
        average = (
            candidate
            & (receipts > 0)
            & (np.abs(receipts - np.rint(annual * 100)) <= 100)
        )
    # Manual 4.5.4.A disallows net losses against other earnings.
    profit = max_(person("farm_operations_income", period), 0)
    return where(member & ~on_ssi & (~own_total | average), profit, 0), average


class wv_works_gross_earned_income(Variable):
    value_type = float
    entity = Person
    label = "Gross earned income counted by West Virginia WORKS"
    documentation = (
        "Farm profit counts as earned income and a farm loss counts as zero. "
        "Profit counts only when a child's parent ID, an own-child count or "
        "the tax return identifies the farmer as a parent of a child at home "
        "or that parent's legal spouse."
    )
    unit = USD
    definition_period = MONTH
    reference = (
        "https://code.wvlegislature.gov/9-9-3/",
        "https://bfa.wv.gov/media/40020/download?inline#page=339",
        "https://bfa.wv.gov/media/40020/download?inline#page=583",
        "https://bfa.wv.gov/media/40020/download?inline#page=592",
    )
    defined_for = StateCode.WV

    def formula(person, period, parameters):
        age_limit = parameters(
            period
        ).gov.hhs.tanf.cash.eligibility.age_limit.non_student
        under_18 = person("age_in_month", period) < age_limit
        # W. Va. Code 9-9-3(j)(2) leaves out "Earnings of minor children",
        # in school or not.
        dependent_child = person("wv_works_has_specified_relative", period) & ~person(
            "wv_works_is_emancipated", period
        )
        # Manual section 4.5.2.A adds a parent under 18 who is enrolled.
        enrolled = in_secondary_school(person, period)
        exempt = under_18 & (dependent_child | enrolled)
        gross_earned = person("tanf_gross_earned_income", period)
        farm, averaged = _parents_farm_profit(person, period, parameters, gross_earned)
        return where(exempt, 0, where(averaged, farm, gross_earned + farm))
