from policyengine_us.model_api import *


def roth_ira_phaseout_range(person, period, phase_out):
    filing_status = person.tax_unit("filing_status", period)
    separate = filing_status == filing_status.possible_values.SEPARATE
    lives_with_spouse = person.tax_unit("cohabitating_spouses", period) | (
        person.marital_unit.nb_persons() == 2
    )
    dependent = person("is_tax_unit_dependent", period)
    dependent_lives_with_spouse = person("dependent_lives_with_spouse", period)
    single_schedule = (separate & ~lives_with_spouse & ~dependent) | (
        dependent & ~dependent_lives_with_spouse
    )
    separate_schedule = dependent & dependent_lives_with_spouse
    start = select(
        [single_schedule, separate_schedule],
        [phase_out.start.SINGLE, phase_out.start.SEPARATE],
        default=phase_out.start[filing_status],
    )
    width = select(
        [single_schedule, separate_schedule],
        [phase_out.width.SINGLE, phase_out.width.SEPARATE],
        default=phase_out.width[filing_status],
    )
    return start + width, width


def roth_ira_phaseout_fraction(magi, end, width):
    return clip((end - magi.astype(np.float64)) / width, 0, 1)


def roth_ira_phased_limit(limit, fraction, phase_out):
    interval = phase_out.rounding_interval
    # Keep an exact multiple from rounding up because of float division.
    intervals = np.round(limit * fraction / interval, 10)
    rounded = np.ceil(intervals) * interval
    return where(fraction > 0, max_(phase_out.minimum, rounded), 0)
