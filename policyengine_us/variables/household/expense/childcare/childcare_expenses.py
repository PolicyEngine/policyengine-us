from policyengine_us.model_api import *
from policyengine_us.tools.general import any_entered
from policyengine_us.tools.social_security_inputs import holds_dataset_inputs
from policyengine_us.variables.gov.hhs.ccdf.child_care_charges_providers_absorb import (
    counted_programs,
    listed_amounts,
)
from policyengine_us.variables.gov.hhs.ccdf.child_care_subsidies_above_provider_bills import (
    COMPARED_PAYMENTS,
    PAYMENTS_ABOVE_BILLS,
)
from policyengine_us.variables.gov.hhs.ccdf.regular_child_care_charges_providers_absorb import (
    REGULAR_CARE_WRITE_OFFS,
)
from policyengine_us.variables.gov.states.dc.dhs.ccsp.dc_ccsp_charges_above_rate import (
    dc_subsidy_agrees,
)
from policyengine_us.variables.household.expense.childcare.pre_subsidy_childcare_expenses import (
    get_childcare_bill,
)

# What subsidy programs take off a family's child care bills: their payments,
# and the charges their rules bar providers from collecting, which never reach
# the family.
SUBSIDIES_AND_WRITE_OFFS = (
    "child_care_subsidies",
    "child_care_charges_providers_absorb",
)

# What the formula takes off a bill.
PAYMENTS = (
    "child_care_subsidies",
    "child_care_subsidies_above_provider_bills",
    "regular_child_care_charges_providers_absorb",
)

# The part of each program's payment that covers after-school care. Colorado's
# is the only state program that adds after_school_expenses to the charges it
# pays. Vermont's reads them only to see which children share a bill.
AFTER_SCHOOL_SUBSIDIES = {"co_child_care_subsidies": "co_ccap_after_school_subsidy"}


def payment_names(spm_unit, period, parameters):
    """The payments and write-offs, then the amounts that they add up."""
    yield from PAYMENTS
    yield from counted_programs(spm_unit, period, parameters)
    yield from COMPARED_PAYMENTS
    yield from PAYMENTS_ABOVE_BILLS
    yield from REGULAR_CARE_WRITE_OFFS.values()
    # An entered share can exceed the rate that Vermont takes it off.
    yield "vt_ccfap_assigned_family_share"


def reported_childcare_expenses(spm_unit, period):
    """Adjust reported payments by the reform's change in what subsidy
    programs take off the bill. A lower county rate can cut a payment
    without raising the family's share, because the provider absorbs the
    difference."""
    reported = spm_unit("spm_unit_pre_subsidy_childcare_expenses", period)
    simulation = spm_unit.simulation
    if not simulation.compares_with_current_law:
        return reported
    # Supplied values were checked against this simulation's IDs when they were
    # supplied; otherwise current law's values come from the current-law copy.
    if any(
        simulation.supplied_current_law_value(name, period) is None
        for name in SUBSIDIES_AND_WRITE_OFFS
    ):
        current_law_spm_unit = simulation.current_law_simulation().populations[
            "spm_unit"
        ]
        if not (
            np.array_equal(spm_unit.ids, current_law_spm_unit.ids)
            and np.array_equal(spm_unit.members.ids, current_law_spm_unit.members.ids)
            and np.array_equal(
                spm_unit.members_entity_id, current_law_spm_unit.members_entity_id
            )
        ):
            raise ValueError(
                "The reform and baseline SPM-unit populations do not match."
            )
    subsidy, absorbed = SUBSIDIES_AND_WRITE_OFFS
    payment = spm_unit(subsidy, period)
    baseline_payment = spm_unit.current_law(subsidy, period)
    change = payment - baseline_payment
    absorbed_change = spm_unit(absorbed, period) - spm_unit.current_law(
        absorbed, period
    )
    # A positive annual entry that doesn't match DC's monthly payments
    # leaves the provider's share unknown. Comparing it with a known share
    # would turn missing information into a change in the family's bill.
    # Zero means no aid, and repeal ends the provider's obligation.
    compare = (absorbed_change != 0) & (payment > 0) & (baseline_payment > 0)
    if np.any(compare):
        compare &= spm_unit.household("state_code", period) == StateCode.DC
    if np.any(compare):
        # The state payment goes to zero under either form of repeal,
        # even when a separate national total was supplied.
        compare &= spm_unit("dc_child_care_subsidies", period) > 0
        baseline = simulation.current_law_simulation().populations["spm_unit"]
        known = dc_subsidy_agrees(spm_unit, period, payment) & dc_subsidy_agrees(
            baseline, period, baseline_payment
        )
        absorbed_change = where(compare & ~known, 0, absorbed_change)
    return reported - (change + absorbed_change)


class childcare_expenses(Variable):
    value_type = float
    entity = SPMUnit
    label = "Child care expenses"
    # Keep omitted annual inputs distinct from reported zero net expenses.
    default_value = -0.0
    definition_period = YEAR
    documentation = (
        "What the family pays for child care after subsidies, as deductions in "
        "other programs read it. It leaves out an SPM unit's bill that goes to "
        "18-year-olds because no one in the unit is under 18, except in Texas, "
        "where it includes the whole bill."
    )
    unit = USD

    def formula(spm_unit, period, parameters):
        # On its sample invoices in a January 13, 2026 memo on prekindergarten
        # and CCFAP tuition (PDF pages 1 and 6), Vermont's Child Development
        # Division takes the state's payment off tuition.
        bill = get_childcare_bill(spm_unit, period, minors_only=True)
        # The payments and write-offs that the programs calculate only lower a
        # bill. Without any charge, skip every state's program: tax branches
        # ask for this often. Charges that offset each other, a bill without a
        # charge per person, or an entered payment need them all.
        charges = spm_unit.members("pre_subsidy_childcare_expenses", period)
        if not (
            charges.any()
            or bill.any()
            or any_entered(
                spm_unit.simulation, payment_names(spm_unit, period, parameters)
            )
        ):
            return spm_unit.filled_array(0.0)
        subsidies = spm_unit("child_care_subsidies", period)
        # What one provider collects above its bill pays none of another's.
        above_bills = spm_unit("child_care_subsidies_above_provider_bills", period)
        paid = subsidies - above_bills
        # The bill leaves out after-school care, so neither a payment for that
        # care nor the after-school charges a provider absorbs come off it.
        after_school = listed_amounts(
            spm_unit, period, parameters, AFTER_SCHOOL_SUBSIDIES
        )
        paid = paid - min_(after_school, max_(paid, 0))
        absorbed = spm_unit("regular_child_care_charges_providers_absorb", period)
        return max_(bill - paid - absorbed, 0)

    def formula_2024(spm_unit, period, parameters):
        if holds_dataset_inputs(spm_unit.simulation):
            has_child = add(spm_unit, period, ["is_child"]) > 0
            paid = max_(reported_childcare_expenses(spm_unit, period), 0)
            return where(has_child, paid, 0)
        return childcare_expenses.formula(spm_unit, period, parameters)
