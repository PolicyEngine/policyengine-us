import numpy as np

from policyengine_us.model_api import *
from policyengine_us.variables.household.demographic.person._parent_links import (
    group_member_indices,
)


class dc_tanf_deemed_parent_income(Variable):
    value_type = float
    entity = Person
    label = "Income deemed from an excluded SSI parent for DC TANF"
    unit = USD
    definition_period = MONTH
    defined_for = StateCode.DC
    reference = (
        "https://code.dccouncil.gov/us/dc/council/code/sections/4-205.11#(b)",
        "https://code.dccouncil.gov/us/dc/council/code/sections/4-205.22#(b)(2)",
        "https://code.dccouncil.gov/us/dc/council/code/sections/4-205.52#(c)",
    )

    # The first one-person payment amount is available in October 2016.
    def formula_2016_10_01(person, period, parameters):
        excluded_parent = person("dc_tanf_receives_ssi", period) & person(
            "is_parent", period
        )
        p = parameters(period).gov.states.dc.dhs.tanf
        earnings = max_(
            person("dc_tanf_gross_earned_income", period)
            - p.income.deductions.deemed_parent_earnings,
            0,
        )
        unearned = person("dc_tanf_gross_unearned_income", period)
        support = min_(
            person("child_support_received", period), p.income.deductions.child_support
        )
        # The schedule citing § 4-205.52(c) also supplies the payment-level
        # fallback for years without a separate standard of assistance.
        size = 1 + _outside_dependents(person, period)
        schedule = p.standard_payment
        allowance = schedule.amount[min_(size, schedule.max_unit_size)]
        excess = max_(earnings + unearned - support - allowance, 0)
        return where(excluded_parent, excess, 0)


def _outside_dependents(person, period):
    """Count co-resident tax dependents outside each filer's paid unit."""
    dependent = person("is_tax_unit_dependent", period.this_year)
    excluded = person("dc_tanf_receives_ssi", period) | person(
        "dc_gac_eligible_child", period
    )
    household = person.household.reference_entity.members_entity_id
    unit = person.spm_unit.reference_entity.members_entity_id
    count = np.zeros(person.count, dtype=int)
    for member in group_member_indices(person.tax_unit):
        index = np.maximum(member, 0)
        count += (
            (member >= 0)
            & dependent[index]
            & (household[index] == household)
            & (excluded[index] | (unit[index] != unit))
        )
    return where(person("is_tax_unit_head_or_spouse", period), count, 0)
