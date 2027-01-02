from datetime import date

from policyengine_us.model_api import *
from policyengine_us.variables.gov.ssa.ssi.eligibility.status._ssi_age_attainment import (
    ssi_age_attainment_month,
)
from policyengine_us.variables.gov.states.nh.dhhs.ssp._nh_ssp_couple import (
    nh_ssp_spouse,
    spouse_value,
)


def _paid_share_of_month(person, period, parameters):
    """Share of the grant that He-W 670.04 pays in the month of turning 65.

    A half month is paid only if the person is 65 for all of it. He-W
    642.02(a) goes by the birthday. SSI counts from the day before it, so a
    birthday on the 1st falls into the month after the one SSI names.
    """
    # He-W 642.02 in this version took effect on February 27, 2024.
    if (period.start.year, period.start.month) < (2024, 3):
        return 1
    year = period.this_year
    day = person("social_security_birth_day", year)
    exact = person("ss_calculator_birth_date", year)
    missing = (day == 0) & (exact != "")
    if np.any(missing):
        month = person("social_security_birth_month", year)
        day = day.copy()
        for i in np.flatnonzero(missing):
            try:
                birthday = date.fromisoformat(str(exact[i]))
            except ValueError:
                continue
            if birthday.year + 65 == year.start.year and month[i] in (
                0,
                birthday.month,
            ):
                day[i] = birthday.day
    if not np.any(day > 0):
        return 1
    attained = ssi_age_attainment_month(person, period, parameters)
    turning = (day > 0) & (period.start.month == attained)
    # He-W 642.02(b): disability aid continues through the month of turning 65.
    turning = turning & ~person("nh_ssp_disability_eligible", year)
    second_half = (day >= 2) & (day <= 16)
    return where(turning, where(second_half, 0.5, 0), 1)


class nh_ssp(Variable):
    value_type = float
    entity = Person
    label = "New Hampshire State Supplement Program"
    definition_period = MONTH
    unit = USD
    defined_for = "nh_ssp_eligible"
    documentation = (
        "For age-based aid only, the birth month and day determine "
        "which half months qualify for payment. Without a birth day or an "
        "exact birth date for this year, the whole month is paid."
    )
    reference = (
        # PDF pages 14-16
        "https://www.medicaid.gov/medicaid/spa/downloads/NH-26-0001.pdf#page=14",
        "https://gc.nh.gov/rules/state_agencies/he-w600.html",  # He-W 642.02(a)-(b) and 670.04(c), (d) and (i).
        "https://www.dhhs.nh.gov/sr_htm/html/sr_26-01_dated_01_26.htm",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.states.nh.dhhs.ssp
        arrangement = person("nh_ssp_living_arrangement", period)
        spouse = nh_ssp_spouse(person, period)
        size = person("nh_ssp_assistance_group_size", period)
        # He-W 658.03(e) and 648.04(b): the standard of need is the SSI maximum
        # for the group plus the minimum payment level less the standard
        # disregard, so it moves with each SSI cost-of-living increase.
        ssi = parameters(period).gov.ssa.ssi.amount
        disregard = p.standard_disregard[size]
        level = p.minimum_payment_level
        one_person = ssi.individual + level.one_person[arrangement] - disregard
        two_person = ssi.couple + level.two_person - disregard
        standard = select(
            [size == 3, size == 2],
            [p.three_person_need, two_person],
            default=one_person,
        )
        income = person("nh_ssp_countable_income", period)
        grant = np.floor(max_(standard - income, 0) + 0.5)
        # He-W 670.03(a)(4): no payment when the rounded grant is below the minimum.
        grant = where(grant >= p.minimum_payment, grant, 0)
        # He-W 670.03(c) reduces "the adult category grant pursuant to (a)", and
        # the rule does not apply the minimum again afterwards, so a reduced $2
        # grant pays $1. Either spouse's flag reduces the group grant.
        reduction = person("nh_ssp_grant_reduction_applies", period)
        reduction = reduction | spouse_value(reduction, spouse, False)
        grant = np.floor(grant * (1 - reduction * p.grant_reduction_fraction) + 0.5)
        # Applicant spouses split the couple's grant.
        eligible = person("nh_ssp_eligible", period)
        recipients = eligible.astype(int) + spouse_value(eligible, spouse, False)
        share = _paid_share_of_month(person, period, parameters)
        # A spouse who gets the aid already keeps the group's grant for the month.
        share = where(spouse_value(eligible, spouse, False), 1, share)
        return grant * share / max_(recipients, 1)
