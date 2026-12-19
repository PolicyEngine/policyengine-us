"""Read a supplied monthly input that a formula would otherwise recalculate."""

from policyengine_core.data_storage.store_history import next_sequence_number

from policyengine_us.model_api import has_input_for_period


def monthly_input(person, period, name):
    """Return an input supplied for this month, or None to calculate the month.

    A supplied zero counts as supplied, and so does a neutralized or
    abolished variable, as in annual_input. The presence check is recorded
    as annual_input records its own, so Core drops the caller's cached month
    when a branch supplies the input later.
    """
    simulation = person.simulation
    holder = simulation.get_holder(name)
    # Core records dependencies by store order. It has no public method for
    # this record, so the adapter calls the holder's private one.
    holder._record_store(period, next_sequence_number())

    abolitions = simulation.tax_benefit_system.parameters(period).gov.abolitions
    # Core adds no abolition parameter for an input variable.
    abolished = getattr(abolitions, name, False)
    if (
        holder.variable.is_neutralized
        or abolished
        or has_input_for_period(simulation, name, period)
    ):
        return person(name, period)
    return None
