from policyengine_us.model_api import *
from policyengine_us.variables.household.demographic.person._parent_links import (
    co_resident_parent_indices,
)


def _receives_ssi(person, period):
    return person("ssi", period) > 0


def _dependent_child(person, period, parameters):
    # W.S. 42-2-104(b), as in wy_power_parent_of_ssi_child.
    p = parameters(period).gov.hhs.tanf.cash.eligibility.age_limit
    student = person("is_in_secondary_school", period.this_year)
    return person("age", period.this_year) < where(student, p.student, p.non_student)


class wy_power_unit_member(Variable):
    value_type = bool
    entity = Person
    label = "Member of the Wyoming POWER assistance unit"
    definition_period = MONTH
    defined_for = StateCode.WY
    reference = "https://dfs.wyo.gov/about/policy-manuals/snap-and-power-policy-manual/"

    def formula(person, period, parameters):
        # Section 507 excludes SSI recipients and their income.
        return ~_receives_ssi(person, period)
