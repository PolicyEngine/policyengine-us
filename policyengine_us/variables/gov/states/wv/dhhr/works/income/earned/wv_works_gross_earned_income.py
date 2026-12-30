from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.wv.dhhr.works.income.earned.wv_works_in_secondary_school import (
    in_secondary_school,
)
from policyengine_us.variables.household.demographic.person._parent_links import (
    has_parent_ids,
    linked_child_count,
)


def _parents_farm_profit(person, period, parameters, gross_earned):
    year = period.this_year
    child = person("is_child", year)
    outside = child | person("is_grandparent_raising_grandchild", year)
    # Without parent IDs, assume the child's filers are the parents.
    unnamed = person.tax_unit.any(child & ~has_parent_ids(person, year))
    parent = ~outside & (
        (linked_child_count(person, year, child) > 0)
        | (person("own_children_in_household", year) > 0)
        | (person("is_tax_unit_head_or_spouse", year) & unnamed)
    )
    # Manual 3.4.1.A includes a parent's legal spouse even on another return.
    member = parent | (~outside & person.marital_unit.any(parent))
    on_ssi = person("receives_ssi", period) | (person("ssi", period) > 0)

    # A total differing from this person's listed earnings is already complete.
    sources = parameters(period).gov.hhs.tanf.cash.income.sources.earned
    listed = add(person, period, sources)
    own_total = np.abs(gross_earned - listed) >= 0.01
    # Manual 4.5.4.A disallows net losses against other earnings.
    profit = max_(person("farm_operations_income", period), 0)
    return where(member & ~on_ssi & ~own_total, profit, 0)


class wv_works_gross_earned_income(Variable):
    value_type = float
    entity = Person
    label = "Gross earned income counted by West Virginia WORKS"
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
        farm = _parents_farm_profit(person, period, parameters, gross_earned)
        return where(exempt, 0, gross_earned + farm)
