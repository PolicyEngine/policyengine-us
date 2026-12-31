from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.ga.dfcs.tanf.income._rounding import (
    sum_monthly_sources,
    truncate_monthly_amount,
)
from policyengine_us.variables.household.demographic.person._parent_links import (
    has_parent_ids,
    linked_child_count,
)


def _parent_payments(person, period):
    year = period.this_year
    child = person("ga_tanf_is_child", period)
    adult = ~child & ~person("is_grandparent_raising_grandchild", year)
    # Infer parenthood from a return only for children without parent IDs.
    unlinked_child = person.tax_unit.any(child & ~has_parent_ids(person, year))
    filer = person("is_tax_unit_head_or_spouse", year)
    # A grandparent's child count may already be explained by a grown child.
    grown_children = linked_child_count(person, year, ~child)
    parent = adult & (
        (linked_child_count(person, year, child) > 0)
        | (person("own_children_in_household", year) > grown_children)
        | (filer & unlinked_child)
    )
    member = parent | (adult & person.marital_unit.any(parent))
    payments = sum_monthly_sources(
        person, period, ["disability_benefits", "strike_benefits"]
    )
    return where(member, max_(payments, 0), 0)


class ga_tanf_gross_unearned_income(Variable):
    value_type = float
    entity = Person
    label = "Georgia TANF gross unearned income"
    unit = USD
    definition_period = MONTH
    reference = (
        "https://rules.sos.ga.gov/gac/290-2-28",
        "https://pamms.dhs.ga.gov/dfcs/tanf/1530/",
        "https://pamms.dhs.ga.gov/dfcs/tanf/1540/",
        "https://pamms.dhs.ga.gov/dfcs/tanf/1605/",
        "https://pamms.dhs.ga.gov/dfcs/tanf/1610/",
    )
    defined_for = StateCode.GA

    def formula(person, period, parameters):
        sources = parameters(period).gov.states.ga.dfcs.tanf.income.sources.unearned
        rent = truncate_monthly_amount(person("rental_income", period))
        managed = person("ga_tanf_managed_rental_income", period)
        # Preserve the existing treatment of losses and unclassified rent.
        income = sum_monthly_sources(person, period, sources) + where(
            managed > 0, 0, rent
        )
        # DFCS Chart 1530.1 (MT 79) includes third-party disability and strike pay.
        if period.start >= (2025, 2, 1):
            income = income + _parent_payments(person, period)
        return income
