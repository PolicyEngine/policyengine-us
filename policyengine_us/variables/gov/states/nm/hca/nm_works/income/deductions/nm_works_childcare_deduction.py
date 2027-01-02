from policyengine_us.model_api import *
from policyengine_us.tools.general import any_entered, reform_changed_variable
from policyengine_us.tools.own_entries import reported
from policyengine_us.variables.household.demographic.age.age_in_month import (
    each_age_in_month,
)
from policyengine_us.variables.household.demographic.person._parent_links import (
    linked_child_count,
)
from policyengine_us.variables.household.expense.childcare.pre_subsidy_childcare_expenses import (
    annual_charge_cents,
    itemizes_childcare_charges,
    reports_childcare_charge,
)


def subsidy_for_new_mexico(spm_unit, year, parameters):
    """What child_care_subsidies holds for a family in New Mexico.

    Without an entry or a reform, only New Mexico's program can pay one. The
    total would work out every state's program for every family, a long
    calculation over a national dataset that needs the total for nothing else.
    A reform's comparison with current law reads the total anyway.
    """
    total = "child_care_subsidies"
    program = "nm_child_care_subsidies"
    simulation = spm_unit.simulation
    programs = parameters(year).gov.hhs.ccdf.child_care_subsidy_programs or []
    system = simulation.tax_benefit_system
    worked_out = simulation.get_holder(total).get_known_periods(
        branch_name=simulation.branch_name
    )
    if (
        # Read a total that the simulation already holds.
        year in worked_out
        or simulation.compares_with_current_law
        or programs.count(program) != 1
        or any(
            reform_changed_variable(system, name, year) for name in [total, *programs]
        )
        # An entry can change the total or give another state's payment.
        or any_entered(simulation, {total, *programs} - {program})
    ):
        return spm_unit(total, year)
    return spm_unit(program, year)


class nm_works_childcare_deduction(Variable):
    value_type = float
    entity = SPMUnit
    label = "New Mexico Works childcare deduction"
    unit = USD
    definition_period = MONTH
    reference = (
        "https://www.srca.nm.gov/parts/title08/08.102.0520.html",
        "https://www.law.cornell.edu/regulations/new-mexico/8-102-520-12-NMAC",
    )
    defined_for = StateCode.NM

    def formula(spm_unit, period, parameters):
        # Per 8.102.520.12(D) NMAC, child care deduction varies by age:
        # Under age 2: up to $200
        # Age 2 or older: up to $175
        p = parameters(period).gov.states.nm.hca.nm_works.income.deductions.childcare

        person = spm_unit.members
        is_dependent = person("is_tax_unit_dependent", period)
        # Use monthly_age with the yearly fallback for omitted family members.
        age = each_age_in_month(person, period)
        year = period.this_year
        paid = spm_unit("childcare_expenses", year).astype(np.float64)
        subsidy = subsidy_for_new_mexico(spm_unit, year, parameters)
        itemized = itemizes_childcare_charges(spm_unit, year)
        charges = person("pre_subsidy_childcare_expenses", year).astype(np.float64)
        total = spm_unit.sum(charges)
        bill = spm_unit("spm_unit_pre_subsidy_childcare_expenses", year)

        # Another unit's entries can suppress the automatic split of a
        # family bill or the calculation of net expenses. Keep explicit zeros.
        pooled = (bill > 0) & ~spm_unit.any(reports_childcare_charge(person, year))
        # Split across all sharers, then keep only the children's shares.
        sharers = person("shares_childcare_bill", year)
        shares = sharers & person("is_child", year)
        fraction = spm_unit.sum(shares) / max_(spm_unit.sum(sharers), 1)
        gross = where(pooled, bill * fraction, total)
        missing = (
            (gross > 0)
            & (paid == 0)
            & ~reported(spm_unit, "childcare_expenses", year)
            & ((pooled & (total == 0)) | np.signbit(paid))
        )
        if missing.any():
            missing = missing & (itemized | spm_unit.any(shares))
            paid = where(missing, max_(gross - subsidy, 0), paid)

        # Max deduction per child based on age
        childcare_max_per_child = p.amount.calc(age) * is_dependent
        total_childcare_max = spm_unit.sum(childcare_max_per_child)

        # A subsidy leaves the allocation known only for a single charge.
        # A parent can also report a family bill on their own person.
        charged = charges > 0
        parent = (person("own_children_in_household", year) > 0) | (
            linked_child_count(person, year) > 0
        )
        total_cents = annual_charge_cents(total)
        paid_cents = annual_charge_cents(paid)
        known = (
            itemized
            & ~spm_unit.any(charged & (~is_dependent | parent))
            & (annual_charge_cents(bill) <= total_cents)
            & (annual_charge_cents(paid + subsidy) <= total_cents)
            & (
                (paid_cents == total_cents)
                | ((spm_unit.sum(charged) == 1) & (paid_cents <= total_cents))
            )
        )
        capped = spm_unit.sum(min_(charges / MONTHS_IN_YEAR, childcare_max_per_child))
        limit = where(known, capped, total_childcare_max)
        deduction = min_(paid / MONTHS_IN_YEAR, limit)
        return where(spm_unit("nm_works_pregnancy_only", period), 0, deduction)
