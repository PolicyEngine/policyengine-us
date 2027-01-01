from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.dc.dhs.ccsp.dc_ccsp_countable_income import (
    current_family_rules,
)
from policyengine_us.variables.gov.states.dc.dhs.ccsp.eligibility.qualified_activity_or_need.dc_ccsp_caregiver import (
    child_rule,
    caregiver_matches,
    children_in_care,
)


class dc_ccsp_eligible(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Eligible for DC Child Care Subsidy Program (CCSP)"
    definition_period = MONTH
    defined_for = StateCode.DC
    reference = "https://osse.dc.gov/sites/default/files/dc/sites/osse/publication/attachments/DC%20Child%20Care%20Subsidy%20Program%20Policy%20Manual.pdf#page=8"

    def formula(spm_unit, period, parameters):
        return spm_unit.any(spm_unit.members("dc_ccsp_payable_child", period))


class dc_ccsp_payable_child(Variable):
    value_type = bool
    entity = Person
    label = "Child meeting all DC child care subsidy tests"
    definition_period = MONTH
    defined_for = StateCode.DC

    def formula(person, period, parameters):
        spm_unit = person.spm_unit
        eligible_child = children_in_care(person, period)
        asset_eligible = spm_unit("dc_ccsp_asset_eligible", period)
        income_eligible = spm_unit("dc_ccsp_income_eligible", period)
        income_test_waived = child_rule(
            person,
            period,
            "dc_ccsp_income_test_waived",
            "dc_ccsp_child_income_test_waived",
        )
        qualified_activity_or_need_eligible = child_rule(
            person,
            period,
            "dc_ccsp_qualified_activity_or_need_eligible",
            "dc_ccsp_child_activity_or_need",
        )
        return (
            eligible_child
            & asset_eligible
            & (income_eligible | income_test_waived)
            & qualified_activity_or_need_eligible
        )


def in_free_place(person, period):
    """Children in care whose place costs nothing beside a sibling's paid one.

    An entered charge of zero shows a free place if the family lists every
    child in care, nobody else has a charge and the charges add up to its
    bill. A blank is stored as -0.0 and says nothing.
    """
    year = period.this_year
    name = "pre_subsidy_childcare_expenses"
    if not current_family_rules(period) or not has_input_for_period(
        person.simulation, name, year
    ):
        return np.zeros(person.count, dtype=bool)
    charge = person(name, year)
    reported = np.isfinite(charge) & ~np.signbit(charge)
    attending = person("childcare_attending_days_per_month", year) > 0
    listed = where(attending, person("is_child", year) & reported, charge == 0)
    family = person.spm_unit
    cents = np.rint(charge.astype(np.float64) * 100)
    bill = family("spm_unit_pre_subsidy_childcare_expenses", year)
    total = np.rint(bill.astype(np.float64) * 100)
    complete = (total > 0) & (family.sum(cents) == total) & family.all(listed)
    return complete & attending & (charge == 0)


def payment_children(person, period):
    # A unit decision still ranks only the children in care (§5.1).
    together = (
        children_in_care(person, period)
        if current_family_rules(period)
        else person("dc_ccsp_eligible_child", period)
    )
    # Section 5.1 puts the fee on children who receive subsidized care.
    paid_place = ~in_free_place(person, period)
    simulation = person.simulation
    if period in simulation.get_holder("dc_ccsp_eligible").get_input_periods(
        simulation.branch_name
    ):
        return together & paid_place
    child = person("dc_ccsp_payable_child", period)
    settled, _ = caregiver_matches(person, period, child)
    return where(settled, child, together) & paid_place
