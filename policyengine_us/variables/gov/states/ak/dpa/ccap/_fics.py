import numpy as np


def fics_groups(spm_unit, period, parameters):
    """Group families by schedule date and look up the corresponding monthly SMI."""
    start = spm_unit("ak_ccap_certification_start_date", period)
    supplied = start <= np.datetime64(period.stop.date)
    # SPM unit size approximates parents and minor children in the CCAP family.
    size = spm_unit("spm_unit_size", period)
    fics_smi = parameters.gov.states.ak.dpa.ccap.income.fics_smi
    if np.any(~supplied):
        # A twelve-month certification can have begun eleven months ago.
        # If schedules differ, retain HHS SMI and the earlier percentages.
        current = period.start.date
        earliest = period.start.offset(-11, "month").date
        if np.array_equal(fics_smi(current).amounts, fics_smi(earliest).amounts):
            yield current, ~supplied, fics_smi(current).calc(size[~supplied])
        else:
            yield earliest, ~supplied, np.zeros(np.count_nonzero(~supplied))
    for schedule_date in np.unique(start[supplied]):
        selected = start == schedule_date
        instant = schedule_date.item()
        yield instant, selected, fics_smi(instant).calc(size[selected])
