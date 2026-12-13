from policyengine_core.model_api import MONTH, YEAR, max_, min_, where
from policyengine_core.parameters import get_parameter

from policyengine_us.tools.default_uprating import DEFAULT_DOLLAR_INPUT_UPRATING
from policyengine_us.tools.per_capita_uprating import per_capita_path


def _source_period(holder, period, branch):
    inputs = holder.get_input_periods(branch)
    if not inputs:
        return None
    if period in inputs:
        return period
    from policyengine_core.simulations.simulation import _latest_input_key

    # Core uprates from an earlier annual input before trying carryover.
    return max(
        (candidate for candidate in inputs if candidate.start <= period.start),
        key=lambda candidate: (
            holder.variable.uprating is not None
            and candidate.unit == YEAR
            and candidate.start < period.start,
            _latest_input_key(candidate, YEAR),
        ),
        default=None,
    )


def _recurring_share(gross, excluded):
    return max_(gross - excluded, 0) / where(gross > 0, gross, 1)


def railroad_benefits_after_one_time_exclusions(
    person, period, *components, prior_year_components=()
):
    gross = person("railroad_benefits", period)
    simulation = person.simulation
    holder = simulation.get_holder("railroad_benefits")
    branch = simulation.branch_name
    source = _source_period(holder, period, branch)

    def excluded(year):
        exclusions = (
            components if year == period else components + prior_year_components
        )
        return sum(max_(person(name, year), 0) for name in exclusions)

    parts = holder.variable.adds
    if source == period or (source is None and not parts):
        return max_(gross - excluded(period), 0)

    if parts:
        sources = {
            name: _source_period(simulation.get_holder(name), period, branch)
            for name in parts
        }
        if any(sources.values()) or source is None:
            recurring = gross
            for name, part_source in sources.items():
                if part_source is None or part_source == period:
                    continue
                award_year = part_source.this_year
                # Awards are reported against the combined amount. Use the
                # share still countable in each component's source year.
                part_gross = sum(person(part, award_year) for part in parts)
                share = _recurring_share(part_gross, excluded(award_year))
                recurring = recurring - person(name, period) * (1 - share)
            return max_(recurring - excluded(period), 0)

        # A historical direct total remains usable when no split input is
        # available. Project its recurring share on the gross input's index.
        from policyengine_core.simulations.simulation import _uprating_index_value

        index = get_parameter(
            simulation.tax_benefit_system.parameters,
            per_capita_path(DEFAULT_DOLLAR_INPUT_UPRATING),
        )
        start = _uprating_index_value(index, source.start)
        end = _uprating_index_value(index, period.start)
        factor = end / start if start and end is not None else 1
        gross = holder.get_array(source, branch) * factor

    source_gross = holder.get_array(source, branch)
    share = _recurring_share(source_gross, excluded(source.this_year))
    return max_(gross * share, 0)


def railroad_benefits_by_receipt_month(person, period):
    """Recurring benefits, the 12-month average of dated awards and the month's award.

    An award without a receipt month counts in neither amount, because no input
    shows whether it has arrived.
    """
    year = period.this_year
    gross = max_(person("railroad_benefits", year), 0)
    reported_awards = max_(
        person("railroad_benefits_retroactive_lump_sum", year), 0
    ) + max_(person("railroad_benefits_nonretroactive_lump_sum", year), 0)
    awards = min_(gross, reported_awards)
    dated_total = sum(
        max_(person("railroad_benefits_lump_sum_received", month), 0)
        for month in year.get_subperiods(MONTH)
    )
    dated_awards = min_(dated_total, awards)
    dated_month = max_(person("railroad_benefits_lump_sum_received", period), 0)
    received = dated_month * dated_awards / where(dated_total > 0, dated_total, 1)
    recurring = person("railroad_benefits_excluding_retroactive_lump_sum", year) / 12
    return recurring, dated_awards / 12, received
