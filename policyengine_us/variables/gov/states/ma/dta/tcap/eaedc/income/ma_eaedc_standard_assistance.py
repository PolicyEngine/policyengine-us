from policyengine_us.model_api import *

DAYS_PER_WEEK = 7


def _unit_size(spm_unit, period):
    person = spm_unit.members
    member_count = spm_unit.sum(person("ma_eaedc_assistance_unit_member", period))
    person_count = spm_unit.nb_persons()
    spm_size = spm_unit("spm_unit_size", period)
    spm_size = where(spm_size > 0, spm_size, max_(person_count, 1))
    inferred_size = where(member_count < person_count, member_count, spm_size)
    reported_size = spm_unit("ma_eaedc_reported_assistance_unit_size", period)
    unit_size = max_(where(reported_size > 0, reported_size, inferred_size), 1)
    return where(member_count > 0, unit_size, 0)


class ma_eaedc_standard_assistance(Variable):
    value_type = float
    entity = SPMUnit
    label = "Massachusetts EAEDC standard assistance"
    unit = USD
    definition_period = MONTH
    defined_for = StateCode.MA
    reference = (
        "https://www.mass.gov/doc/chapter-704-financial-eligibility/download#page=59",
        "https://www.mass.gov/lists/emergency-aid-to-the-elderly-disabled-and-children-eaedc-grant-calculation",
    )

    def formula(spm_unit, period, parameters):
        n = _unit_size(spm_unit, period)
        living_arrangement = spm_unit("ma_eaedc_living_arrangement", period)
        p = parameters(period).gov.states.ma.dta.tcap.eaedc.standard_assistance.amount
        p1 = p.base[living_arrangement]
        pn = p.additional[living_arrangement]
        standard = p1 + pn * (n - 1)
        # Recover the approved rate in cents before the monthly conversion.
        daily_rate = spm_unit("ma_eaedc_rest_home_daily_rate", period).astype(
            np.float64
        )
        daily_rate_cents = np.rint(max_(daily_rate, 0) * 100)
        per_diem_cents = daily_rate_cents * DAYS_PER_WEEK * p.rest_home_weeks_per_month
        standard_cents = np.rint(standard * 100)
        # Round the monthly total before Core stores the result at single precision.
        rest_home_standard = np.rint(standard_cents + per_diem_cents) / 100

        tafdc_eligible = spm_unit("ma_tafdc_eligible", period)
        rest_home_rate_applies = (
            living_arrangement == living_arrangement.possible_values.E
        ) & ~tafdc_eligible
        return where(
            n > 0, where(rest_home_rate_applies, rest_home_standard, standard), 0
        )

    def formula_2025_04_01(spm_unit, period, parameters):
        living_arrangement = spm_unit("ma_eaedc_living_arrangement", period)
        unit_size = _unit_size(spm_unit, period)
        p = parameters(period).gov.states.ma.dta.tcap.eaedc.standard_assistance.amount
        rows = p.published_rows
        last_row_size = rows.last_size[living_arrangement]
        row_size = clip(unit_size, 1, last_row_size).astype(int)
        row_amount = where(
            row_size == 1,
            p.base[living_arrangement],
            rows.amount[row_size][living_arrangement],
        )
        standard = row_amount + p.additional[living_arrangement] * (
            unit_size - row_size
        )
        # Arrangement E keeps the existing allowance and approved per diem.
        standard = where(
            living_arrangement == living_arrangement.possible_values.E,
            ma_eaedc_standard_assistance.formula(spm_unit, period, parameters),
            standard,
        )
        return where(unit_size > 0, standard, 0)
