from policyengine_core.errors import ParameterNotFoundError
from policyengine_us.model_api import *
from policyengine_us.tools.general import has_input_for_period
from policyengine_us.variables.gov.states.ut.dwf.fep.ut_fep_excluded import (
    family_child,
    family_parents,
)
from policyengine_us.variables.household.demographic.person._parent_links import (
    group_member_indices,
    linked_child_count,
)


class ut_fep_child_support_deduction(Variable):
    value_type = float
    entity = SPMUnit
    label = "Child support deducted for Utah FEP"
    documentation = (
        "Calculated result, not an input. Deduct the year's child support "
        "when all adults appear to belong to the case. From March 2009 the "
        "sole included adult, a parent or a parent's spouse can also deduct "
        "their own support if all nondependent adults on the return are "
        "included and no other such adult in a separate marital unit is "
        "identified as a parent by child count alone. "
        "An amount in ut_fep_child_support_paid, "
        "zero included, counts for its "
        "month. The other months share the rest of the year's support."
    )
    unit = USD
    definition_period = MONTH
    reference = (
        "https://rules.utah.gov/wp-content/uploads/uac09_03.pdf#page=270",
        "https://rules.utah.gov/wp-content/uploads/uac19_06.pdf#page=211",
    )
    defined_for = StateCode.UT

    def formula(spm_unit, period, parameters):
        in_case = spm_unit("ut_fep_all_adults_in_case", period.this_year)
        if period.start.year >= 2008:
            in_case = in_case & ~ssi_in_month(spm_unit, period)
        return where(in_case, add(spm_unit, period, ["child_support_expense"]), 0)

    def formula_2009_03_01(spm_unit, period, parameters):
        return support_cents(spm_unit, period, parameters) / 100


def ssi_in_month(spm_unit, period):
    # R986-200-205(2)(a). Match entitlement and take-up on the same person.
    person = spm_unit.members
    receipt = person("receives_ssi", period)
    try:
        paid = person("ssi", period) > 0
        entitled = person("ssi_if_takes_up", period) > 0
        take_up = person("takes_up_ssi_if_eligible", period.this_year)
        receipt = receipt | paid | (entitled & take_up)
    except ParameterNotFoundError:
        # Historical SSI parameters can be missing. Keep reported receipt.
        pass
    return spm_unit.any(receipt)


def cents(amount):
    """Recover cents only when they reproduce the stored amount exactly."""
    raw = amount.astype(np.float64) * 100
    whole = np.rint(raw)
    return where((whole / 100).astype(amount.dtype) == amount, whole, raw)


def support_cents(spm_unit, period, parameters):
    person = spm_unit.members
    in_case = spm_unit("ut_fep_all_adults_in_case", period.this_year)
    # DWS 441-4. Only the payer's return matters for their annual
    # expense. An outside couple can share a return with each other.
    adult = ~family_child(person, period, parameters)
    included = adult & ~person("ut_fep_excluded", period)
    candidate = adult & ~person("is_tax_unit_dependent", period.this_year)
    eligible_return = candidate & ~person.tax_unit.any(candidate & ~included)
    parents, _ = family_parents(person, period.this_year, ~adult)
    # A count alone on a shared return can refer to the payer rather
    # than the minor. A parent ID or a shared marriage resolves this.
    count_only = (
        candidate
        & included
        & parents
        & (linked_child_count(person, period.this_year, ~adult) == 0)
    )
    marriage = person.marital_unit
    units = marriage.reference_entity.members_entity_id
    for member in group_member_indices(person.tax_unit):
        eligible_return &= ~(
            (member >= 0) & count_only[member] & (units[member] != units)
        )
    # An unspecified marital unit can contain the entire household.
    spouse = (marriage.nb_persons() == 2) & marriage.any(parents)
    sole = spm_unit.project(spm_unit.sum(included) == 1)
    payer = included & eligible_return & (sole | parents | spouse)
    allowed = (spm_unit.project(in_case) | payer) & ~spm_unit.project(
        ssi_in_month(spm_unit, period)
    )
    entered, share = months_without_entry(person, period)
    paid = cents(person("ut_fep_child_support_paid", period))
    return spm_unit.sum(where(entered, paid, where(allowed, share, 0)))


def months_without_entry(person, period):
    """Return the current month entry mask and the unallocated share in cents.

    The payer's monthly amounts come out of the year's support first, so the
    year never counts more than the larger of the two.
    """
    name = "ut_fep_child_support_paid"
    year = period.this_year
    entered_now = np.zeros(person.count, dtype=bool)
    blank_months = np.zeros(person.count)
    known = np.zeros(person.count)
    for month in year.get_subperiods(MONTH):
        # Read even a blank month so a later branch write invalidates the share.
        paid = person(name, month)
        if not has_input_for_period(person.simulation, name, month):
            blank_months += 1
            continue
        entered = (paid != 0) | ~np.signbit(paid)
        if month == period:
            entered_now = entered
        blank_months += ~entered
        known += where(entered, cents(paid), 0)
    rest = max_(cents(person("child_support_expense", year)) - known, 0)
    share = rest / max_(blank_months, 1)
    return entered_now, share
