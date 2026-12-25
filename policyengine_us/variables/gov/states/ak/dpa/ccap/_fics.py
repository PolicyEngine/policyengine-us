import numpy as np


def fics_groups(spm_unit, period, parameters):
    """Group families by schedule date and look up the corresponding monthly SMI."""
    start = spm_unit("ak_ccap_certification_start_date", period)
    schedule_dates = np.where(
        start <= np.datetime64(period.stop.date),
        start,
        np.datetime64(period.start.date),
    )
    # SPM unit size approximates parents and minor children in the CCAP family.
    size = spm_unit("spm_unit_size", period)
    fics_smi = parameters.gov.states.ak.dpa.ccap.income.fics_smi
    for schedule_date in np.unique(schedule_dates):
        selected = schedule_dates == schedule_date
        instant = schedule_date.item()
        yield instant, selected, fics_smi(instant).calc(size[selected])
