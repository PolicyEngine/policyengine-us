import numpy as np

from policyengine_us.model_api import max_, where
from policyengine_us.variables.household.demographic.person._parent_links import (
    has_parent_ids,
    linked_child_count,
)


def parents_farm_profit(person, period):
    """Annual Schedule F profit of a parent or spouse (256P.01, subd. 3)."""
    # Laws 2015, ch. 71, art. 5, sections 31 and 35 enacted 256P.06.
    if (period.start.year, period.start.month) < (2016, 8):
        return np.zeros(person.count)

    year = period.this_year
    child = person("is_child", year)
    outside = child | person("is_grandparent_raising_grandchild", year)
    filer = person("is_tax_unit_head_or_spouse", year)
    # Infer parenthood from filing only if a child lacks parent IDs and
    # no other adult on the return could be that child's parent.
    unlinked_child = person.tax_unit.any(child & ~has_parent_ids(person, year))
    other_adult = person.tax_unit.any(~child & ~filer)
    parent = ~outside & (
        (linked_child_count(person, year, child) > 0)
        | (person("own_children_in_household", year) > 0)
        | (filer & unlinked_child & ~other_adult)
    )
    member = parent | (~outside & person.marital_unit.any(parent))
    # SSI recipients are outside the assistance unit (142G.17, subd. 3), and a
    # parent or stepparent under 20 enrolled at least half time in school has no
    # countable earnings (256P.06, subd. 2; 142G.02, subds. 12 and 48).
    # Another family's entry of ssi or is_full_time_student stores zeros here
    # (policyengine-core#810), so also read what decides the two.
    on_ssi = (
        person("receives_ssi", period)
        | (person("ssi", period) > 0)
        | (
            person("takes_up_ssi_if_eligible", year)
            & (person("ssi_if_takes_up", period) > 0)
        )
    )
    student = (person("age_in_month", period) < 20) & (
        person("is_full_time_student", year)
        | person("is_part_time_college_student", year)
        | person("is_full_time_college_student", year)
        | person("is_in_k12_school", year)
        | person("is_in_secondary_school", year)
    )
    profit = np.round(person("farm_operations_income", year).astype(np.float64), 2)
    return where(member & ~on_ssi & ~student, max_(profit, 0), 0)
