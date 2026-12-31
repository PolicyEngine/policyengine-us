import numpy as np
from policyengine_us.model_api import MONTH, MONTHS_IN_YEAR, select, where
from policyengine_us.variables.gov.states.de.dss.poc.de_poc_countable_income import (
    reported,
)
from policyengine_us.variables.gov.states.hi.bessd.ccap.hi_ccap_age_group import (
    HICCAPAgeGroup,
)
from policyengine_us.variables.gov.states.hi.bessd.ccap.hi_ccap_monthly_care_hours import (
    calculated_care_hours,
)
from policyengine_us.variables.gov.states.hi.bessd.ccap.hi_ccap_provider_category import (
    HICCAPProviderCategory,
)


def _income_and_limit(spm_unit, period, exhibits):
    """Monthly income and limit in cents, the size's row and people beyond 15."""
    income = spm_unit("hi_ccap_countable_income", period).astype(np.float64)
    size = np.maximum(spm_unit("spm_unit_size", period.this_year), 1)
    limits = np.asarray(exhibits.income_limits, dtype=float)
    row = np.minimum(size, limits.size).astype(int) - 1
    extra = np.maximum(size - limits.size, 0)
    limit = limits[row] + extra * exhibits.additional_person_income_limit
    return np.rint(income * 100), np.rint(limit * 100), row, extra


def within_exhibit_iii_limit(spm_unit, period, exhibits):
    income, limit, _, _ = _income_and_limit(spm_unit, period, exhibits)
    return income <= limit


def exhibit_iii_share(spm_unit, period, exhibits, otherwise):
    """The family's share of the payment, by the first column that holds its income.

    A family above the limit is only eligible through a waiver. Exhibit III
    has no share for it, so the fallback rate stays. A family with care ordered
    by a court pays no share (Hawaii CCDF Plan FFY 2019–2021, p. 157, under
    HAR 17-798.2-9(b)(1) and -14(b)(2)).
    """
    income, limit, row, extra = _income_and_limit(spm_unit, period, exhibits)
    tops = np.asarray(exhibits.copay_band_tops, dtype=float)[row]
    more = np.asarray(exhibits.additional_person_copay_band_tops, dtype=float)
    in_band = income[:, None] <= (tops + extra[:, None] * more) * 100
    share = np.asarray(exhibits.copay_rates, dtype=float)[in_band.argmax(axis=1)]
    court_ordered = spm_unit.any(
        spm_unit.members("hi_ccap_court_ordered_protective_care", period)
    )
    return where(court_ordered, 0, where(income <= limit, share, otherwise))


def _care_hours(person, period):
    """Monthly hours of care, and whether they were entered for this child.

    Once one home enters hours for a month, every child without an entry is
    stored with zero hours. Calculate that child's hours instead.
    """
    entered = reported(person, "hi_ccap_monthly_care_hours", period)
    hours = person("hi_ccap_monthly_care_hours", period)
    return where(entered, hours, calculated_care_hours(person, period)), entered


def months_of_care(person, year):
    """Whether a child has care in the year, and how many months share its bill.

    Hawaii pays for one month's care at a time (HAR 17-798.2-13(e)), so a month
    entered with zero hours has no part of the yearly bill.
    """
    in_care = np.zeros(person.count, dtype=bool)
    months = np.full(person.count, MONTHS_IN_YEAR)
    for month in year.get_subperiods(MONTH):
        hours, entered = _care_hours(person, month)
        in_care |= hours > 0
        months -= entered & (hours <= 0)
    return in_care, np.maximum(months, 1)


def exhibit_i_rate(person, period, exhibits):
    """The highest monthly rate by type of care, age and monthly hours."""
    category = person("hi_ccap_provider_category", period)
    types = HICCAPProviderCategory
    infant = person("hi_ccap_age_group", period) == HICCAPAgeGroup.INFANT_TODDLER
    accredited = category == types.ACCREDITED_CENTER
    center = accredited | (category == types.LICENSED_CENTER_OR_GROUP_HOME)
    family_home = (category == types.REGISTERED_FAMILY) | (
        category == types.NAFCC_ACCREDITED_FAMILY
    )
    exempt = category == types.LEGALLY_EXEMPT
    licensed_school = category == types.LICENSED_BEFORE_AFTER_SCHOOL
    exempt_school = category == types.EXEMPT_BEFORE_AFTER_SCHOOL
    rates = exhibits.monthly_rates
    table = np.asarray(
        [
            rates.center_infant_toddler,
            rates.accredited_center,
            rates.licensed_center,
            rates.family_home_infant_toddler,
            rates.family_home,
            rates.exempt_infant_toddler,
            rates.exempt,
            rates.licensed_before_after_school,
            rates.exempt_before_after_school,
        ],
        dtype=float,
    )
    # Summer and intersession care has the rates of a licensed center (2).
    row = select(
        [
            center & infant,
            accredited,
            family_home & infant,
            family_home,
            exempt & infant,
            exempt,
            licensed_school,
            exempt_school,
        ],
        [0, 1, 3, 4, 5, 6, 7, 8],
        default=2,
    ).astype(int)
    hours, _ = _care_hours(person, period)
    floors = exhibits.hours_from
    standard = (hours[:, None] >= np.asarray(floors.standard)).argmax(axis=1)
    school = (hours[:, None] >= np.asarray(floors.before_after_school)).argmax(axis=1)
    column = np.where(licensed_school | exempt_school, school, standard)
    return where(hours >= 1, table[row, column], 0)
