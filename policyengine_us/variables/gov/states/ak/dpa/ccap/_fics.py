import numpy as np

MONTHS_CERTIFIED = 12


def months_since_certification(spm_unit, period):
    """Count months since a running certification began, 0 in its first month or without one."""
    start = spm_unit("ak_ccap_certification_start_date", period)
    month = np.datetime64(period.start.date, "M")
    months = (month - start.astype("datetime64[M]")).astype(int)
    return np.where((months > 0) & (months < MONTHS_CERTIFIED), months, 0)


def contribution_income(spm_unit, period):
    """Hold the contribution when income rises during a certification, lower it when income falls."""
    countable = spm_unit("ak_ccap_countable_income", period)
    certified = spm_unit("ak_ccap_countable_income_at_certification", period)
    return np.where(certified > 0, np.minimum(countable, certified), countable)


def fics_groups(spm_unit, period, parameters):
    """Group families by schedule date and look up the corresponding monthly SMI."""
    start = spm_unit("ak_ccap_certification_start_date", period)
    supplied = start <= np.datetime64(period.stop.date)
    # SPM unit size approximates parents and minor children in the CCAP family.
    size = spm_unit("spm_unit_size", period)
    p = parameters.gov.states.ak.dpa.ccap.income
    fics_smi = p.fics_smi
    current = period.start.date

    def on_record(date):
        # Before the model's first percentages, the month keeps its own.
        return date if p.smi_rate(date) is not None else current

    if np.any(~supplied):
        # A twelve-month certification can have begun eleven months ago.
        # If schedules differ, retain HHS SMI and the earlier percentages.
        earliest = on_record(period.start.offset(-11, "month").date)
        if np.array_equal(fics_smi(current).amounts, fics_smi(earliest).amounts):
            yield current, ~supplied, fics_smi(current).calc(size[~supplied])
        else:
            # Above the earlier limit, a family can only be on the new schedule.
            countable = spm_unit("ak_ccap_countable_income", period)
            above = countable > spm_unit("hhs_smi", period) * p.smi_rate(earliest)
            earlier, later = ~supplied & ~above, ~supplied & above
            yield earliest, earlier, np.zeros(np.count_nonzero(earlier))
            yield current, later, fics_smi(current).calc(size[later])
    for schedule_date in np.unique(start[supplied]):
        selected = start == schedule_date
        instant = on_record(schedule_date.item())
        yield instant, selected, fics_smi(instant).calc(size[selected])
