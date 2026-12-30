from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.de.dhss.tanf.eligibility.de_tanf_is_assistance_unit_member import (
    is_unit_member,
    own_total,
)
from policyengine_us.variables.gov.states.de.dss.poc.de_poc_countable_income import (
    reported,
)
from policyengine_us.variables.household.demographic.person._parent_links import (
    has_parent_ids,
    linked_child_count,
)


def _parents_farm_profit(person, period):
    year = period.this_year
    child = person("de_tanf_is_dependent_child", period)
    adult = ~child & ~person("is_grandparent_raising_grandchild", year)
    # Infer parenthood from the return only for children without parent IDs.
    unlinked_child = person.tax_unit.any(child & ~has_parent_ids(person, year))
    # A grandparent's count may already be explained by a grown child.
    grown = linked_child_count(person, year, ~child)
    parent = adult & (
        (linked_child_count(person, year, child) > 0)
        | (person("own_children_in_household", year) > grown)
        | (person("is_tax_unit_head_or_spouse", year) & unlinked_child)
    )
    parent_or_spouse = adult & person.marital_unit.any(parent)
    # Schedule F is already net of expenses. Losses cannot offset other earnings.
    return where(parent_or_spouse, max_(person("farm_operations_income", period), 0), 0)


class de_tanf_gross_earned_income(Variable):
    value_type = float
    entity = Person
    label = "Delaware TANF gross earned income per person"
    unit = USD
    definition_period = MONTH
    defined_for = StateCode.DE
    reference = (
        # DSSM 4004.1(2): self-employment proceeds less business expenses.
        "https://archive.regulations.delaware.gov/AdminCode/title16/Department%20of%20Health%20and%20Social%20Services/Division%20of%20Social%20Services/Delaware%20Social%20Services%20Manual/4000.pdf#page=5",
        "https://dhss.delaware.gov/wp-content/uploads/sites/2/2026/10/TANF-State-Plan-2026-2029.pdf#page=9",
        "https://dhss.delaware.gov/wp-content/uploads/sites/2/2026/06/Delaware-TANF-State-Plan-2023-2026.pdf#page=6",
        "https://dhss.delaware.gov/wp-content/uploads/sites/2/dss/pdf/tanf_ffy2012_stateplan.pdf#page=5",
        # DSSM 4006(4) and the State Plan's section on computing the benefit
        "https://archive.regulations.delaware.gov/AdminCode/title16/Department%20of%20Health%20and%20Social%20Services/Division%20of%20Social%20Services/Delaware%20Social%20Services%20Manual/4000.pdf#page=10",
        "https://dhss.delaware.gov/wp-content/uploads/sites/2/2026/10/TANF-State-Plan-2026-2029.pdf#page=14",
    )

    def formula(person, period, parameters):
        # Dependent children's earnings don't count, whether or not they attend
        # school. Neither do the earnings of a person outside the unit: DSSM
        # 4006(4) leaves out an SSI recipient's income, and the State Plan uses
        # the income "for the assistance unit".
        is_child = person("de_tanf_is_dependent_child", period)
        is_member = is_unit_member(person, period, parameters)
        counts = is_member & ~is_child
        total = own_total(person, "tanf_gross_earned_income", period, parameters)
        if period.start >= (2011, 10, 1):
            complete = reported(person, "tanf_gross_earned_income", period)
            total = total + where(complete, 0, _parents_farm_profit(person, period))
        return where(counts, total, 0)
