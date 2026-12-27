"""Read each person's support figures from the latest year that has any."""

from policyengine_core.data_storage.store_history import next_sequence_number

from policyengine_us.model_api import *

PAYMENTS = "care_and_support_payments_from_tax_filer"
COSTS = "care_and_support_costs"


def _entered_by_year(person, period, name):
    """Return the amounts entered for each year up to this one, by first day.

    Core stores one person's entry as an entry for everyone, with zero for the
    others, and an entry for a later year then hides everyone's earlier ones
    (https://github.com/PolicyEngine/policyengine-core/issues/810). So this
    reads the entries themselves, not a value Core carried to this year.
    """
    simulation = person.simulation
    holder = simulation.get_holder(name)
    # The result depends on which years hold an entry. Core has no public
    # method to record that. This is the record it makes when it carries an
    # entry forward, so an entry a branch adds later, for any year, drops the
    # branch's cached result.
    simulation._get_store_history().record_derived(name, next_sequence_number())
    if holder.variable.is_neutralized:
        return {}
    branch_name = simulation.branch_name
    entered = [
        entry
        for entry in holder.get_input_periods(branch_name=branch_name)
        if entry.unit == YEAR and entry.start <= period.start
    ]
    # An entry for several years can start on the same day as one for a single
    # year. Each person then keeps the shortest entry that has an amount for
    # them, so one person's entry doesn't erase another's.
    entered.sort(key=lambda entry: entry.size)
    amounts = {}
    for entry in entered:
        entry_amounts = holder.get_array(entry, branch_name)
        shorter = amounts.get(entry.start)
        amounts[entry.start] = (
            entry_amounts
            if shorter is None
            else where(shorter > 0, shorter, entry_amounts)
        )
    return amounts


def support_figures(person, period):
    """Return each person's support figures and the year they were entered for.

    Both amounts come from one year: the latest, up to this one, in which the
    person has a payment or a cost above zero. Returns the payments, the costs
    and a list of (year, mask) pairs, where the mask marks the people whose
    figures come from that year. Someone with no figures has zero for both and
    is in no mask.
    """
    payments_by_year = _entered_by_year(person, period, PAYMENTS)
    costs_by_year = _entered_by_year(person, period, COSTS)
    payments = np.zeros(person.count, dtype=np.float32)
    costs = np.zeros(person.count, dtype=np.float32)
    found = np.zeros(person.count, dtype=bool)
    no_entry = np.zeros(person.count, dtype=np.float32)
    sources = []
    for start in sorted({*payments_by_year, *costs_by_year}, reverse=True):
        year_payments = payments_by_year.get(start, no_entry)
        year_costs = costs_by_year.get(start, no_entry)
        from_year = ~found & ((year_payments > 0) | (year_costs > 0))
        if not from_year.any():
            continue
        payments = where(from_year, year_payments, payments)
        costs = where(from_year, year_costs, costs)
        found |= from_year
        sources.append((start.period(YEAR), from_year))
    return payments, costs, sources


def share_from_amounts(payments, costs):
    """Return the payments divided by the costs, or zero without any costs."""
    share = np.zeros_like(costs)
    mask = costs > 0
    share[mask] = payments[mask] / costs[mask]
    return share
