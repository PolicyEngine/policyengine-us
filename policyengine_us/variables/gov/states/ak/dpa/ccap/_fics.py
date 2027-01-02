import numpy as np

from policyengine_us.variables.gov.states.ak.dpa.ccap.eligibility.ak_ccap_family_member import (
    ccap_smi,
    certification_start,
    months_since_certification,
)

# A change of three months or less is temporary (manual 2026, section 4270-5).
LASTING_MONTHS = 4


def contribution_income(spm_unit, period, parameters):
    """Hold the contribution when income rises during a certification, lower it when income falls."""
    countable = spm_unit("ak_ccap_countable_income", period)
    certified = spm_unit("ak_ccap_countable_income_at_certification", period)
    months = months_since_certification(spm_unit, period)
    smi_rate = parameters.gov.states.ak.dpa.ccap.income.smi_rate
    copay = parameters(period).gov.states.ak.dpa.ccap.copay
    # Zero elapsed months also covers a missing or future start. Only an
    # entered average can be positive in the actual first month.
    start = certification_start(spm_unit, period).astype("datetime64[M]")
    month = np.datetime64(period.start.date, "M")
    first_month = (start == month) & (month >= np.datetime64("2019-08"))
    running = (
        ((months > 0) | first_month)
        & (certified > 0)
        & copay.temporary_decrease_disregard_in_effect
    )
    held = np.where(certified > 0, np.minimum(countable, certified), countable)
    held = np.where(running, certified, held)
    incomes = [countable]
    protected = np.full(months.shape, np.inf)
    for elapsed in range(1, months.max(initial=0) + 1):
        earlier = period.offset(-elapsed, "month")
        # The model has no Alaska amounts before its first percentages.
        if smi_rate(earlier.start) is None:
            break
        income = spm_unit("ak_ccap_countable_income", earlier)
        # Zero is an income, not a gap, if the parents worked or studied that month.
        known = (income > 0) | spm_unit("ak_ccap_parent_in_eligible_activity", earlier)
        income = np.where(known & (elapsed <= months), income, np.inf)
        # April and August 2019 manuals §4100-2 B. A lower contribution
        # effective in April through July stays in force until renewal.
        # Walking backwards, compare April–July with March–June. The
        # infinity mask excludes gaps and months before certification.
        if earlier.start.year == 2019 and 3 <= earlier.start.month <= 6:
            lower = incomes[-1]
            fall = np.isfinite(income) & (lower < income)
            protected = np.where(fall, np.minimum(protected, lower), protected)
        first = elapsed == months
        if np.any(first & np.isfinite(protected)):
            # Only an entered average can be positive at certification.
            average = spm_unit("ak_ccap_countable_income_at_certification", earlier)
            held = np.where(first & (average == 0), np.minimum(held, protected), held)
        held = np.where(first & (certified == 0), np.minimum(held, income), held)
        incomes.append(income)
        if len(incomes) >= LASTING_MONTHS:
            # A lasting fall keeps its contribution when income rises again.
            lasting = np.max(incomes[-LASTING_MONTHS:], axis=0)
            held = np.minimum(held, lasting)
    # Check the remaining four-month windows containing this month. Unknown
    # future months, including those beyond December, add no evidence of a rise.
    peak = countable
    for ahead in range(1, LASTING_MONTHS):
        if not np.any(running & (peak < held)):
            break
        if period.start.month + ahead <= 12:
            later = period.offset(ahead, "month")
            income = spm_unit("ak_ccap_countable_income", later)
            known = (income > 0) | spm_unit(
                "ak_ccap_parent_in_eligible_activity", later
            )
            peak = np.where(known, np.maximum(peak, income), peak)
        needed = LASTING_MONTHS - ahead
        if len(incomes) >= needed:
            level = np.maximum(peak, np.max(incomes[:needed], axis=0))
            held = np.where(running, np.minimum(held, level), held)
    return held


def family_size(spm_unit, period):
    """Count the SPM unit without the relatives outside the CCAP family."""
    outside = spm_unit.sum(~spm_unit.members("ak_ccap_family_member", period))
    return spm_unit("spm_unit_size", period.this_year) - outside


def fics_groups(spm_unit, period, parameters):
    """Group families by schedule date and look up the corresponding monthly SMI."""
    start = certification_start(spm_unit, period)
    supplied = start <= np.datetime64(period.stop.date)
    size = family_size(spm_unit, period)
    p = parameters.gov.states.ak.dpa.ccap.income
    fics_smi = p.fics_smi
    current = period.start.date

    def on_record(date):
        # Before the model's first percentages, the month keeps its own.
        return date if p.smi_rate(date) is not None else current

    if np.any(~supplied):
        # A twelve-month certification can have begun eleven months ago.
        # If schedules differ, keep the earlier percentages up to its limit.
        earliest = on_record(period.start.offset(-11, "month").date)
        if np.array_equal(fics_smi(current).amounts, fics_smi(earliest).amounts):
            yield current, ~supplied, fics_smi(current).calc(size[~supplied])
        else:
            # Above the earlier limit, a family can only be on the new schedule.
            # Under 7 AAC 41.335(b) the limit appears in the schedule and
            # cannot exceed the applicable share of the federal median.
            countable = spm_unit("ak_ccap_countable_income", period)
            rate = p.smi_rate(earliest)
            limit = ccap_smi(spm_unit, period, parameters) * rate
            listed = fics_smi(earliest).calc(size)
            printed = np.floor(listed * rate + 0.5)
            limit = np.where(listed > 0, np.minimum(printed, limit), limit)
            above = countable > limit
            earlier, later = ~supplied & ~above, ~supplied & above
            yield earliest, earlier, np.zeros(np.count_nonzero(earlier))
            yield current, later, fics_smi(current).calc(size[later])
    for schedule_date in np.unique(start[supplied]):
        selected = start == schedule_date
        instant = on_record(schedule_date.item())
        yield instant, selected, fics_smi(instant).calc(size[selected])
