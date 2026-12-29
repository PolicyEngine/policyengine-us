from math import prod

from policyengine_us.model_api import *
from policyengine_us.tools.general import has_input_for_period


def joint_return_amount(tax_unit, period, amount, couple=None, *, same_home=False):
    """Add the two amounts of spouses who file separate returns.

    `amount` holds one value per tax unit. Every other tax unit keeps its own.
    `couple` marks the filers of those returns, one on each. Without it, they
    are two people who each head a separate-filing unit and share a marital
    unit with nobody else. When a situation omits marital units,
    `infer_missing_marital_units` can pair the only two separate filers in a
    household, unless something entered says they aren't a couple.
    """
    person = tax_unit.members
    if couple is None:
        filing_status = tax_unit("filing_status", period)
        separate = filing_status == filing_status.possible_values.SEPARATE
        separate_head = person("is_tax_unit_head", period) & tax_unit.project(separate)
        couple = (person.marital_unit.nb_persons() == 2) & (
            person.marital_unit.sum(separate_head) == 2
        )
    if same_home:
        home = person.household.reference_entity.members_entity_id
        couple = couple & (
            person.marital_unit.min(home) == person.marital_unit.max(home)
        )
    # Only the filer of a separate return can be in such a couple, so
    # each tax unit sums at most one couple member's combined amount.
    combined = person.marital_unit.sum(tax_unit.project(amount))
    return where(tax_unit.any(couple), tax_unit.sum(couple * combined), amount)


# These sources are floored once per return. add apportions TANF from
# the SPM unit before the floor. All other sources are floored per person.
_GROUP_SOURCES = {
    "tax_unit_social_security",
    "other_net_gain",
    "section_911_excluded_income",
    "tanf",
}
_GAINS = "nm_modified_gross_income_long_term_capital_gains"
_BUSINESS = "nm_modified_gross_income_partnership_s_corp_income"


def _cents(amount):
    # Accept a whole cent only if storing it again produces exactly the
    # original value. Carry genuine sub-cent fractions through the sum.
    scaled = amount.astype(np.float64) * 100
    nearest = np.rint(scaled)
    return where((nearest / 100).astype(amount.dtype) == amount, nearest, scaled)


def _include_nonresident(person, period, source, amount):
    # These two NM-only sources are zero outside NM. Apply the same
    # PIT-RC lines 9 and 11 rules to the nonresident spouse’s inputs.
    resident = person.household("state_code", period) == StateCode.NM
    if np.all(resident):
        return amount
    if source == _GAINS:
        carryover = max_(0, person("long_term_capital_loss_carryover", period))
        other = person("long_term_capital_gains", period) + carryover
    else:
        partnership = person("partnership_income", period)
        corporation = person("s_corp_income", period)
        other = where(
            (partnership != 0) | (corporation != 0),
            max_(partnership, 0) + max_(corporation, 0),
            person("partnership_s_corp_income", period),
        )
    return where(resident, amount, other)


def modified_gross_income(tax_unit, period, parameters, *, rebate=False):
    """Apply NMAC 3.3.1.10(B) before combining sources or returns."""
    sources = parameters(period).gov.states.nm.tax.income.modified_gross_income
    person = tax_unit.members
    total = 0
    for source in sources:
        if source in _GROUP_SOURCES:
            amount = add(tax_unit, period, [source])
            total = total + max_(_cents(amount) if rebate else amount, 0)
        else:
            amount = person(source, period)
            if rebate and source in (_GAINS, _BUSINESS):
                amount = _include_nonresident(person, period, source, amount)
            total = total + tax_unit.sum(max_(_cents(amount) if rebate else amount, 0))
    return total


def _supplied_returns(tax_unit, period, name):
    # Core fills omitted rows with zero if anyone enters this variable.
    # A zero entered explicitly still replaces that return's sources.
    sim = tax_unit.simulation
    situation = (
        getattr(sim, "situation_input", None)
        or getattr(sim, "_ltss_builder_input", None)
        or {}
    )
    rows = situation.get("tax_units", {})

    def entered(row):
        value = row.get(name)
        if isinstance(value, dict):
            return any(
                str(key) == str(period) and item is not None
                for key, item in value.items()
            )
        return value is not None

    mask = [entered(row) for row in rows.values()]
    if not any(mask):
        # Flat inputs and arrays supplied directly cover all returns.
        return np.ones(tax_unit.count, dtype=bool)
    # Unlisted returns follow the listed ones at each point on the axes.
    points = prod(group[0]["count"] for group in situation.get("axes") or () if group)
    unlisted = tax_unit.count // points - len(mask)
    return np.tile(mask + [False] * unlisted, points)


def property_rebate_income(tax_unit, period, parameters):
    """Combine the two returns in cents before converting back to dollars."""
    name = "nm_modified_gross_income"
    if has_input_for_period(tax_unit.simulation, name, period):
        cents = _cents(tax_unit(name, period))
        supplied = _supplied_returns(tax_unit, period, name)
        if not np.all(supplied):
            cents = where(
                supplied,
                cents,
                modified_gross_income(tax_unit, period, parameters, rebate=True),
            )
    else:
        cents = modified_gross_income(tax_unit, period, parameters, rebate=True)
    return joint_return_amount(tax_unit, period, cents) / 100
