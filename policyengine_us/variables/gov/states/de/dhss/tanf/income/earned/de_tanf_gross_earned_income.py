from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.de.dhss.tanf.eligibility.de_tanf_is_assistance_unit_member import (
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


def _parents_farm_profit(person, period):
    year = period.this_year
    child = person("de_tanf_is_dependent_child", period)
    adult = ~child & ~person("is_grandparent_raising_grandchild", year)
    # Infer parenthood from the return only for children without parent IDs.
    unlinked_child = person.tax_unit.any(child & ~has_parent_ids(person, year))
    # A grandparent's count may already be explained by a grown child. It shows
    # no parent once every child in the family names two others.
    grown = linked_child_count(person, year, ~child)
    names_two = (person("parent_1_id", year) != 0) & (person("parent_2_id", year) != 0)
    open_slot = person.spm_unit.any(child & ~names_two)
    parent = adult & (
        (linked_child_count(person, year, child) > 0)
        | (open_slot & (person("own_children_in_household", year) > grown))
        | (person("is_tax_unit_head_or_spouse", year) & unlinked_child)
    )
    # Without entered marital units, a parent and a grown child on one return can
    # be paired. They are no couple.
    age = person("age_in_month", period)
    paired_with_parent = family_ties(person, period, age)[2]
    couple = ~person.marital_unit.any(paired_with_parent)
    # DSSM 4006(4): the income of a person on SSI doesn't count.
    counts = (parent | (adult & couple & person.marital_unit.any(parent))) & ~on_ssi(
        person, period
    )
    # Schedule F is already net of expenses. Losses cannot offset other earnings.
    return where(counts, max_(person("farm_operations_income", period), 0), 0)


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
