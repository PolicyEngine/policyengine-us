from policyengine_us.model_api import *
from policyengine_us.tools.general import has_input_for_period
from policyengine_us.tools.social_security_inputs import holds_dataset_inputs
from policyengine_us.variables.gov.states.de.dss.poc.de_poc_countable_income import (
    reported,
)
from policyengine_us.variables.household.demographic.person._parent_links import (
    co_resident_parent_indices,
    has_parent_ids,
    household_member_indices,
    linked_child_count,
)
from policyengine_us.variables.gov.states.tx.twc.ccs.tx_ccs import (
    get_tx_ccs_gross_expenses,
)
from policyengine_us.variables.gov.states.vt.dcf.ccfap.vt_ccfap_child_bill import (
    itemizes_childcare_charges,
    reports_childcare_charge,
    restore_vt_pooled_bill,
)
from policyengine_us.variables.household.expense.childcare._family_care_bill import (
    restore_family_bill,
)


class pre_subsidy_childcare_expenses(Variable):
    value_type = float
    entity = Person
    label = "Pre subsidy child care expenses"
    documentation = (
        "Enter each charge before subsidies on the person receiving care. "
        "For care credits, a filer or spouse can report the family bill even "
        "if unable to care for themselves. A charge on a dependent unable to "
        "care for themselves is for their own care. If the dependent pays, "
        "enter only the filer's payments in tax_unit_childcare_expenses. "
        "A capable adult parent or a parent with a positive "
        "own_children_in_household count can report the family bill. "
        "For the federal credit, a capable dependent teen can report care "
        "for a qualifying child in the same home and on the same return. "
        "Leave that child's charge blank and give the teen's person_id as "
        "a parent ID, even if a sibling has a charge. With is_parent alone, "
        "the child must be the only young child and have no parent IDs. "
        "Zero means free care. Neither a link nor a flag proves who paid. "
        "Enter separate charges when only some care qualifies and care days "
        "for each child attending in Wyoming."
    )
    definition_period = YEAR
    # Keep omitted entries numerically zero but distinct from reported free care.
    default_value = -0.0
    unit = USD

    def formula(person, period, parameters):
        # Split the SPM unit's bill evenly among the members it pays for.
        spm_unit = person.spm_unit
        bill = spm_unit("spm_unit_pre_subsidy_childcare_expenses", period)
        shares_bill = person("shares_childcare_bill", period)
        sharers = spm_unit.sum(shares_bill)
        # avoid array divide-by-zero warning by not using where() function
        # see the following GitHub issue for more details:
        # https://github.com/PolicyEngine/policyengine-us/issues/2494
        share = np.zeros_like(bill)
        mask = sharers > 0
        share[mask] = bill[mask] / sharers[mask]
        return share * shares_bill


def restore_ga_family_bill(spm_unit, period, bill, minors_only):
    """Keep a Georgia family's bill when entries by child suppress the split.

    CAPS decides family by family (see ga_caps_child_payment): a charge above
    zero itemizes the family's bill, and otherwise the family's total goes to
    the children without an entered charge. Read the bill the same way here.
    """
    total = spm_unit("spm_unit_pre_subsidy_childcare_expenses", period)
    missing = (bill == 0) & (total > 0)
    if not missing.any() or holds_dataset_inputs(spm_unit.simulation):
        return bill
    person = spm_unit.members
    minor = person("is_child", period)
    # With a child under 18 the ordinary split goes to the children, unless
    # this family says who shares the bill.
    entered = reported(person, "shares_childcare_bill", period)
    assigned = entered & person("shares_childcare_bill", period)
    shares = where(person.spm_unit.any(entered), assigned, minor)
    shares = shares & ~reports_childcare_charge(person, period)
    counted = shares & minor if minors_only else shares
    fraction = spm_unit.sum(counted) / max_(spm_unit.sum(shares), 1)
    restore = missing & spm_unit.any(minor) & spm_unit.any(shares)
    return where(restore, total * fraction, bill)


def get_minors_childcare_charge(person, period):
    """Each person's pre-subsidy charge, less an 18-year-old's split of a bill.

    Child care programs test whether they cover an 18-year-old. Cash, food,
    housing and energy programs that deduct child care set other tests for one
    (school attendance, assistance unit membership, who counts as
    incapacitated), and their formulas don't apply those tests yet. They read
    this charge, which leaves out the part of the SPM unit's bill that goes to
    an 18-year-old. A charge entered for a person passes through, whatever the
    person's age.
    """
    charge = person("pre_subsidy_childcare_expenses", period)
    # A month reads its calendar year. A year keeps its own period, which can
    # start in any month, as an input for it does.
    year = period.this_year if period.unit == MONTH else period
    if has_input_for_period(person.simulation, "pre_subsidy_childcare_expenses", year):
        return charge
    return charge * person("is_child", year)


def annual_charge_cents(amount):
    """Recover cents before adding charges or dividing an annual bill."""
    return np.rint(amount.astype(np.float64) * 100)


def get_childcare_bill(spm_unit, period, minors_only=False):
    """Annual cost before subsidies.

    Texas adds its CCS provider charges. Florida, Vermont, North Carolina and Wyoming
    can retain a family bill when individual entries suppress the usual split.
    """
    person = spm_unit.members
    if minors_only:
        charge = get_minors_childcare_charge(person, period)
    else:
        charge = person("pre_subsidy_childcare_expenses", period)
    bill = spm_unit.sum(charge)
    state = spm_unit.household("state_code", period)
    in_georgia = state == StateCode.GA
    if in_georgia.any():
        restored = restore_ga_family_bill(spm_unit, period, bill, minors_only)
        bill = where(in_georgia, restored, bill)
    in_texas = state == StateCode.TX
    if in_texas.any():
        bill = where(in_texas, get_tx_ccs_gross_expenses(spm_unit, period), bill)
    bill = restore_family_bill(spm_unit, period, bill, minors_only)
    in_vermont = state == StateCode.VT
    if in_vermont.any():
        restored = restore_vt_pooled_bill(spm_unit, period, bill, minors_only)
        bill = where(in_vermont, restored, bill)

    # Florida first models School Readiness in October 2025. A partial
    # list suppresses the default split, but the regular bill still includes
    # the missing minor charges. Keep separate after-school costs out.
    in_fl = (state == StateCode.FL) & (period.start.year >= 2025)
    if in_fl.any() and not holds_dataset_inputs(spm_unit.simulation):
        minor = person("is_child", period)
        has_charge = reports_childcare_charge(person, period)
        entered = reported(person, "shares_childcare_bill", period)
        shares = where(
            person.spm_unit.any(entered), person("shares_childcare_bill", period), minor
        )
        partial = (
            in_fl
            & spm_unit.any(minor & has_charge & (charge > 0))
            & spm_unit.any(minor & shares & ~has_charge)
            & ~spm_unit.any(~minor & has_charge)
        )
        if partial.any():
            total = spm_unit("spm_unit_pre_subsidy_childcare_expenses", period)
            listed = spm_unit.sum(where(has_charge, annual_charge_cents(charge), 0))
            restore = partial & (annual_charge_cents(total) >= listed)
            bill = where(restore, total, bill)

    in_nc = state == StateCode.NC
    # First full calendar year after Wyoming's May 7, 2025 daily rule.
    in_wy = (state == StateCode.WY) & (period.start.year >= 2026)
    missing = (in_nc | in_wy) & (bill == 0)
    if not missing.any() or holds_dataset_inputs(spm_unit.simulation):
        return bill

    total = spm_unit("spm_unit_pre_subsidy_childcare_expenses", period)
    missing = missing & (total > 0)
    if not missing.any():
        return bill

    minor = person("is_child", period)
    entered = reported(person, "shares_childcare_bill", period)
    assigned = entered & person("shares_childcare_bill", period)
    has_charge = reports_childcare_charge(person, period)
    if in_nc.any():
        # With a minor, the ordinary split goes to children unless this
        # family supplied sharing instructions. Keep even an explicit zero.
        shares = where(person.spm_unit.any(entered), assigned, minor)
        eligible = shares & minor if minors_only else shares
        fraction = spm_unit.sum(eligible) / max_(spm_unit.sum(shares), 1)
        restore = missing & in_nc & spm_unit.any(minor) & ~spm_unit.any(has_charge)
        bill = where(restore, total * fraction, bill)
    if in_wy.any():
        # Match wy_ccap_daily_benefit: yes assigns the bill, no excludes
        # that person, and a reported free place takes no share.
        attends = minor & (person("childcare_attending_days_per_month", period) > 0)
        shares = where(person.spm_unit.any(assigned), assigned, attends & ~entered)
        restore = (
            missing
            & in_wy
            & ~itemizes_childcare_charges(spm_unit, period)
            & spm_unit.any(shares & attends & ~has_charge)
        )
        bill = where(restore, total, bill)
    return bill


def cdcc_teen_reporters(person, period, qualifying_child, age_limit):
    """Identify individual teen bills without changing other programs' allocations."""
    name = "pre_subsidy_childcare_expenses"
    reporters = np.zeros(person.count, dtype=bool)
    if not has_input_for_period(person.simulation, name, period):
        return reporters

    teen = (
        person("is_child", period)
        & (person("age", period) >= age_limit)
        & person("is_tax_unit_dependent", period)
        & ~person("is_tax_unit_head_or_spouse", period)
        & ~person("is_incapable_of_self_care", period)
        & (person("own_children_in_household", period) == 0)
        & (person(name, period) > 0)
    )
    if not teen.any():
        return reporters

    omitted = ~reports_childcare_charge(person, period)
    missing = qualifying_child & omitted
    ambiguous = np.zeros(person.count, dtype=bool)
    first, second = co_resident_parent_indices(person, period)
    units = person.tax_unit.reference_entity.members_entity_id
    for parent in (first, second):
        linked = omitted & (parent >= 0)
        matches = missing & (units[parent] == units)
        reporters[parent[linked & matches]] = True
        # The same bill could instead be for a child outside this return
        # or for nonqualifying care. Keep the existing allocation then.
        ambiguous[parent[linked & ~matches]] = True

    # A flag alone cannot distinguish siblings or override a child's links.
    young = person("age", period) < age_limit
    flag = (
        teen
        & person("is_parent", period)
        & (linked_child_count(person, period) == 0)
        & (person.household.sum(young) == 1)
    )
    if flag.any():
        candidate = young & missing & ~has_parent_ids(person, period)
        for child in household_member_indices(person):
            same_return = (child >= 0) & (units[child] == units)
            reporters |= flag & same_return & candidate[child]
    return teen & reporters & ~ambiguous


def childcare_charge_allocation(tax_unit, period, teen_reporters=None):
    """Return which bills support a ceiling, an exact split, and the unassigned amount."""
    person = tax_unit.members
    name = "pre_subsidy_childcare_expenses"
    if not has_input_for_period(person.simulation, name, period):
        return False, False, 0

    # The input array spans all households. Require a positive entry here,
    # and keep the old calculation if provider prices changed the bill.
    spm_unit = tax_unit.spm_unit
    charge = person(name, period).astype(np.float64)
    entered = np.rint(spm_unit.sum(charge) * 100)
    total = np.rint(
        spm_unit("spm_unit_pre_subsidy_childcare_expenses", period).astype(np.float64)
        * 100
    )
    bill = get_childcare_bill(spm_unit, period, minors_only=True)
    gross = np.rint(bill.astype(np.float64) * 100)
    # A parent id or is_parent alone doesn't say whose care a teen's charge
    # pays for. It is the child's bill only if the child has no charge of its
    # own, a reported zero included. With is_parent alone, any child under 13
    # can be the teen's.
    has_charge = reports_childcare_charge(person, period)
    linked = linked_child_count(person, period)
    linked_with_charge = linked_child_count(person, period, has_charge)
    young = person("age", period) < 13
    other_charge = person.spm_unit.any(young & has_charge)
    # A direct is_parent input elsewhere masks both computed parent signals.
    parent = (
        (person("own_children_in_household", period) > 0)
        | ((linked > 0) & (linked_with_charge == 0))
        | (person("is_parent", period) & (linked == 0) & ~other_charge)
    )
    # IRC 21(b)(2): either filer can pay even when unable to care for
    # themselves. A dependent in that position has a charge for their care.
    payer = person("is_tax_unit_head_or_spouse", period) | (
        ~person("is_incapable_of_self_care", period)
        & (~person("is_child", period) | parent)
    )
    names_payer = spm_unit.any((charge > 0) & payer)
    if teen_reporters is not None:
        # Only the reporter's return can itemize this bill for the credit.
        other_payer = spm_unit.any((charge > 0) & payer & ~teen_reporters)
        local = tax_unit.sum(teen_reporters)
        all_local = (local > 0) & (local == spm_unit.sum(teen_reporters))
        names_payer = where(all_local, other_payer, names_payer)
    usable = (
        # A free place also says who can't be the reason for a family bill.
        (spm_unit.any(charge > 0) | (spm_unit.any(has_charge) & (gross > 0)))
        & ~names_payer
        & ((gross == entered) | (gross == total))
    )
    paid = np.rint(spm_unit("childcare_expenses", period).astype(np.float64) * 100)
    exact = (
        usable
        & (total <= entered)
        & (paid == entered)
        & spm_unit.any(person("is_child", period))
    )
    return usable, exact, max_(total - entered, 0) / 100


def covered_children_charges(tax_unit, period, covered, age_limit):
    """Each covered child's charge, and whether the charges settle the return's bill.

    A child of exactly the age limit may have been covered before the birthday,
    so a charge for one keeps the calculation without charges.
    """
    person = tax_unit.members
    charge = person("pre_subsidy_childcare_expenses", period)
    _, exact, _ = childcare_charge_allocation(tax_unit, period)
    at_limit = (person("age", period) == age_limit) & ~covered & (charge > 0)
    return charge * covered, exact & ~tax_unit.any(at_limit)
