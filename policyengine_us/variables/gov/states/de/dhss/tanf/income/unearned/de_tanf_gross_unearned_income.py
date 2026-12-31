from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.de.dhss.tanf.eligibility.de_tanf_is_assistance_unit_member import (
    counted_child_support,
    own_total,
    unearned_income_counts,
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
    "military_retirement_income",
]


def _parent_payments(person, period):
    """Count the additional sources only for likely parents and their spouses."""
    year = period.this_year
    child = person("de_tanf_is_dependent_child", period)
    adult = ~child & ~person("is_grandparent_raising_grandchild", year)
    # A grandparent's own-child count may refer to the grown parent.
    grown = linked_child_count(person, year, ~child)
    # Use the return's filers only for children without parent IDs.
    unlinked_child = person.tax_unit.any(child & ~has_parent_ids(person, year))
    parent = adult & (
        (linked_child_count(person, year, child) > 0)
        | (person("own_children_in_household", year) > grown)
        | (person("is_tax_unit_head_or_spouse", year) & unlinked_child)
    )
    member = parent | (adult & person.marital_unit.any(parent))
    return where(member, max_(add(person, period, PARENT_PAYMENTS), 0), 0)


class de_tanf_gross_unearned_income(Variable):
    value_type = float
    entity = Person
    label = "Delaware TANF gross unearned income per person"
    unit = USD
    definition_period = MONTH
    defined_for = StateCode.DE
    # DSSM 4006(4) and the State Plan's section on computing the benefit
    reference = (
        # DSSM 4004.1 (disability pay) and 4005 (workers' compensation and pensions)
        "https://archive.regulations.delaware.gov/AdminCode/title16/Department%20of%20Health%20and%20Social%20Services/Division%20of%20Social%20Services/Delaware%20Social%20Services%20Manual/4000.pdf#page=5",
        "https://archive.regulations.delaware.gov/AdminCode/title16/Department%20of%20Health%20and%20Social%20Services/Division%20of%20Social%20Services/Delaware%20Social%20Services%20Manual/4000.pdf#page=7",
        "https://archive.regulations.delaware.gov/AdminCode/title16/Department%20of%20Health%20and%20Social%20Services/Division%20of%20Social%20Services/Delaware%20Social%20Services%20Manual/4000.pdf#page=10",
        "https://dhss.delaware.gov/wp-content/uploads/sites/2/2026/10/TANF-State-Plan-2026-2029.pdf#page=14",
    )

    def formula(person, period, parameters):
        # DSSM 4006(4) leaves out an SSI recipient's income, and the State Plan
        # uses the income "for the assistance unit".
        counts = unearned_income_counts(person, period, parameters)
        # Support that a parent on SSI receives for a child in the unit counts
        # (DSSM 4005.1).
        support = counted_child_support(person, period, counts)
        total = own_total(person, "tanf_gross_unearned_income", period, parameters)
        if period.start >= (2011, 10, 1):
            complete = reported(person, "tanf_gross_unearned_income", period)
            total = total + where(complete, 0, _parent_payments(person, period))
        return where(counts, total, support)
