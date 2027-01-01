from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.ma.dta.tcap.eaedc._assistance_unit import (
    one_person_applicants,
    spouse_in_unit,
)

DAYS_PER_WEEK = 7


def unit_size(spm_unit, period, member):
    """The number of people in one unit made up of ``member``."""
    member_count = spm_unit.sum(member)
    person_count = spm_unit.nb_persons()
    spm_size = spm_unit("spm_unit_size", period)
    spm_size = where(spm_size > 0, spm_size, max_(person_count, 1))
    inferred_size = where(member_count < person_count, member_count, spm_size)
    reported_size = spm_unit("ma_eaedc_reported_assistance_unit_size", period)
    size = max_(where(reported_size > 0, reported_size, inferred_size), 1)
    return where(member_count > 0, size, 0)


def _add_rest_home_rate(unit, period, parameters, standard):
    """Add the rest home's approved rate to an arrangement E standard."""
    p = parameters(period).gov.states.ma.dta.tcap.eaedc.standard_assistance.amount
    # Recover the approved rate in cents before the monthly conversion.
    daily_rate = unit("ma_eaedc_rest_home_daily_rate", period).astype(np.float64)
    daily_rate_cents = np.rint(max_(daily_rate, 0) * 100)
    per_diem_cents = daily_rate_cents * DAYS_PER_WEEK * p.rest_home_weeks_per_month
    standard_cents = np.rint(standard * 100)
    # Round the monthly total before Core stores the result at single precision.
    rest_home_standard = np.rint(standard_cents + per_diem_cents) / 100

    living_arrangement = unit("ma_eaedc_living_arrangement", period)
    rest_home_rate_applies = (
        living_arrangement == living_arrangement.possible_values.E
    ) & ~unit("ma_tafdc_eligible", period)
    return where(rest_home_rate_applies, rest_home_standard, standard)


def standard_from_increments(spm_unit, period, parameters, size):
    """One unit's standard as a first amount and one for each further person."""
    living_arrangement = spm_unit("ma_eaedc_living_arrangement", period)
    p = parameters(period).gov.states.ma.dta.tcap.eaedc.standard_assistance.amount
    p1 = p.base[living_arrangement]
    pn = p.additional[living_arrangement]
    standard = _add_rest_home_rate(spm_unit, period, parameters, p1 + pn * (size - 1))
    return where(size > 0, standard, 0)


def standard_from_published_rows(spm_unit, period, parameters, size):
    """One unit's standard from the rows published since April 2025."""
    living_arrangement = spm_unit("ma_eaedc_living_arrangement", period)
    p = parameters(period).gov.states.ma.dta.tcap.eaedc.standard_assistance.amount
    rows = p.published_rows
    last_row_size = rows.last_size[living_arrangement]
    row_size = clip(size, 1, last_row_size).astype(int)
    row_amount = where(
        row_size == 1,
        p.base[living_arrangement],
        rows.amount[row_size][living_arrangement],
    )
    # Arrangement E keeps the existing allowance and approved per diem.
    standard = _add_rest_home_rate(
        spm_unit,
        period,
        parameters,
        row_amount + p.additional[living_arrangement] * (size - row_size),
    )
    return where(size > 0, standard, 0)


def one_person_standards(person, period, parameters):
    """Each person's one-person standard, alone and beside a spouse who applies.

    106 CMR 704.435(A)(3)(a) puts someone who shares shelter costs and "Lives
    with a spouse who is applying for or receiving EAEDC" in arrangement H.
    When only one of two spouses who could apply does, H becomes A.
    """
    p = parameters(period).gov.states.ma.dta.tcap.eaedc.standard_assistance.amount
    unit = person.spm_unit
    arrangement = unit("ma_eaedc_living_arrangement", period)
    arrangements = arrangement.possible_values
    entered = _add_rest_home_rate(unit, period, parameters, p.base[arrangement])
    could_apply = one_person_applicants(person, period)
    spouse = spouse_in_unit(person, period)
    spouse_could_apply = (spouse >= 0) & could_apply[max_(spouse, 0)]
    alone = where(
        spouse_could_apply & (arrangement == arrangements.H), p.base.A, entered
    )
    beside_spouse = where(arrangement == arrangements.A, p.base.H, entered)
    return alone, beside_spouse


def _separate_or_joint(spm_unit, period, parameters, one_unit_standard):
    """The sum of the separate applicants' standards, or else one unit's own."""
    person = spm_unit.members
    member = person("ma_eaedc_assistance_unit_member", period)
    size = unit_size(spm_unit, period, member)
    joint_standard = one_unit_standard(spm_unit, period, parameters, size)
    separate = person("ma_eaedc_separate_applicant", period)
    alone, beside_spouse = one_person_standards(person, period, parameters)
    spouse = spouse_in_unit(person, period)
    spouse_applies = (spouse >= 0) & separate[max_(spouse, 0)]
    standard = where(spouse_applies, beside_spouse, alone)
    separate_standard = spm_unit.sum(where(separate, standard, 0))
    return where(spm_unit.any(separate), separate_standard, joint_standard)


class ma_eaedc_standard_assistance(Variable):
    value_type = float
    entity = SPMUnit
    label = "Massachusetts EAEDC standard assistance"
    unit = USD
    definition_period = MONTH
    defined_for = StateCode.MA
    reference = (
        "https://www.mass.gov/doc/chapter-704-financial-eligibility/download#page=58",
        "https://www.mass.gov/doc/chapter-704-financial-eligibility/download#page=59",
        "https://www.mass.gov/lists/emergency-aid-to-the-elderly-disabled-and-children-eaedc-grant-calculation",
    )

    def formula(spm_unit, period, parameters):
        return _separate_or_joint(
            spm_unit, period, parameters, standard_from_increments
        )

    def formula_2025_04_01(spm_unit, period, parameters):
        return _separate_or_joint(
            spm_unit, period, parameters, standard_from_published_rows
        )
