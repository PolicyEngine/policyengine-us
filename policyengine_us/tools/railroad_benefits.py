from policyengine_core.model_api import MONTH, YEAR, max_, min_, where
from policyengine_core.parameters import get_parameter

from policyengine_us.tools.default_uprating import DEFAULT_DOLLAR_INPUT_UPRATING
from policyengine_us.tools.general import has_input_for_period
from policyengine_us.tools.per_capita_uprating import per_capita_path
from policyengine_us.tools.period_branch import get_override_branch

RAILROAD_LUMP_SUMS = (
    "railroad_benefits_retroactive_lump_sum",
    "railroad_benefits_nonretroactive_lump_sum",
)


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


def railroad_benefits_entered(person, period):
    """Whether the gross benefits, or a part they add up, are entered for this period."""
    simulation = person.simulation
    parts = simulation.get_holder("railroad_benefits").variable.adds or ()
    return any(
        has_input_for_period(simulation, name, period)
        for name in ("railroad_benefits", *parts)
    )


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


def railroad_lump_sums(person, period):
    """The year's retroactive and other lump sums, together at most the gross benefits."""
    gross = max_(person("railroad_benefits", period), 0)
    retroactive, other = (max_(person(name, period), 0) for name in RAILROAD_LUMP_SUMS)
    retroactive = min_(retroactive, gross)
    return retroactive, min_(other, gross - retroactive)


def without_railroad_lump_sums(population, period):
    """The people, or their units, as they would be without the year's railroad lump sums.

    SSI counts a railroad lump sum over the whole year, so an award can end a
    person's SSI in months before it arrives. A program that leaves out SSI
    recipients' income tests receipt here, so an award doesn't bring a recipient's
    other income into its budget. A gross amount projected from an earlier year
    still holds that year's award, so compare amounts, not this year's lump-sum
    inputs. When no one's gross holds an award, this is the population passed in.
    A person whose gross holds no award keeps the same amount either way, so one
    person's award can't change another household's answer.
    """
    person = getattr(population, "members", population)
    gross = person("railroad_benefits", period)
    # Without an award, the recurring amount is the gross amount exactly, so this
    # comparison needs no rounding allowance.
    recurring = min_(person("railroad_benefits_excluding_lump_sums", period), gross)
    if not (gross > recurring).any():
        return population
    branch = get_override_branch(
        person.simulation,
        "without_railroad_lump_sums",
        period,
        {
            "railroad_benefits": recurring,
            **{name: person.filled_array(0.0) for name in RAILROAD_LUMP_SUMS},
        },
    )
    return branch.populations[population.entity.key]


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
    recurring = person("railroad_benefits_excluding_lump_sums", year) / 12
    return recurring, dated_awards / 12, received
