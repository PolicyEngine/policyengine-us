from policyengine_core.model_api import YEAR, max_, where
from policyengine_core.simulations.simulation import _latest_input_key


def railroad_benefits_after_one_time_exclusions(person, period, *components):
    gross = person("railroad_benefits", period)
    simulation = person.simulation
    holder = simulation.get_holder("railroad_benefits")
    branch = simulation.branch_name
    source = period

    if holder.variable.uprating is not None:
        inputs = holder.get_input_periods(branch)
        if period not in inputs:
            # Core uprates from an earlier annual input before trying carryover.
            source = max(
                (candidate for candidate in inputs if candidate.start <= period.start),
                key=lambda candidate: (
                    candidate.unit == YEAR and candidate.start < period.start,
                    _latest_input_key(candidate, YEAR),
                ),
                default=period,
            )

    award_year = (
        source if source.unit == YEAR and source.size == 1 else source.this_year
    )
    excluded = sum(max_(person(name, award_year), 0) for name in components)
    if source == period:
        return max_(gross - excluded, 0)

    # Apply Core's growth to the recurring share of the reported gross.
    source_gross = holder.get_array(source, branch)
    recurring = max_(source_gross - excluded, 0)
    recurring_share = recurring / where(source_gross > 0, source_gross, 1)
    return max_(gross * recurring_share, 0)
