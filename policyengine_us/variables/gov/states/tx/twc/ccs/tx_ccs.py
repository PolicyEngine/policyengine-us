from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.tx.twc.ccs.payment.tx_ccs_payment_rate import (
    get_tx_ccs_daily_rate,
)
from policyengine_us.variables.gov.states.tx.twc.ccs.tx_ccs_care_in_month import (
    ccs_bill_scale,
    ccs_care_months,
)


class tx_ccs(Variable):
    value_type = float
    entity = SPMUnit
    unit = USD
    label = "Texas Child Care Services (CC) program benefit amount"
    definition_period = MONTH
    defined_for = "tx_ccs_eligible"
    reference = "https://www.twc.texas.gov/sites/default/files/ogc/docs/rules-chapter-809-child-care-services-twc.pdf#page=23"

    def formula(spm_unit, period, parameters):
        person = spm_unit.members
        caps = person("tx_ccs_payment_rate", period)
        total_expense = spm_unit("spm_unit_pre_subsidy_childcare_expenses", period)
        annual = _annual_charges(person, period.this_year)
        # Omitted entries use -0.0. Check before arithmetic removes the sign.
        has_annual = ~((annual == 0) & np.signbit(annual))
        itemized = has_annual
        base_charges = max_(annual, 0) / MONTHS_IN_YEAR
        care = ccs_care_months(spm_unit, period.this_year)
        if care is not None:
            in_care = care[period.start.month - 1]
            scale = ccs_bill_scale(care, period)
            total_expense = total_expense * scale
            base_charges = base_charges * spm_unit.project(scale)
        charges = base_charges
        prices = _blended_prices(person, period)

        if prices is not None:
            full_day, part_day, days, schedule = prices
            schedules = schedule.possible_values
            charges, complete = _apply_blended_prices(charges, prices)
            itemized = itemized | complete

            # §809.21(c) caps each price before blending. An unknown price
            # can contribute at most its Board rate to the aggregate estimate.
            def capped_rate(price, day_schedule):
                day_type = schedules.encode(np.full(price.shape, day_schedule.index))
                limit = get_tx_ccs_daily_rate(person, period, parameters, day_type)
                return where(price >= 0, min_(price, limit), limit)

            daily_cap = _blend_daily_rates(
                capped_rate(full_day, schedules.FULL_TIME),
                capped_rate(part_day, schedules.PART_TIME),
            )
            priced = (schedule == schedules.BLENDED) & (
                (full_day >= 0) | (part_day >= 0)
            )
            caps = where(priced, min_(caps, daily_cap * days), caps)

        # Only the remainder can use caps on enrollments without a reported price.
        # Account for pre-replacement annual entries so downward daily-price
        # replacement cannot leak a phantom remainder into unitemized siblings.
        accounted = where(has_annual, max_(base_charges, charges), charges)
        remainder = max_(total_expense - spm_unit.sum(accounted), 0)
        unitemized_cap = spm_unit.sum(where(itemized, 0, caps))
        payment = spm_unit.sum(min_(charges, caps)) + min_(remainder, unitemized_cap)
        if care is not None:
            payment = where(in_care, payment, 0)
        copay = spm_unit("tx_ccs_copay", period)
        return max_(payment - copay, 0)


def _annual_charges(person, period):
    # Ignore the automatic equal split of a household total across children.
    if has_input_for_period(
        person.simulation, "pre_subsidy_childcare_expenses", period
    ):
        return person("pre_subsidy_childcare_expenses", period)
    return np.full(person.count, -0.0)


def _blended_prices(person, period):
    # Check each price separately so a previous month's value cannot fill a gap.
    full = "tx_ccs_provider_full_day_charge"
    part = "tx_ccs_provider_part_day_charge"
    has_full = has_input_for_period(person.simulation, full, period)
    has_part = has_input_for_period(person.simulation, part, period)
    if not (has_full or has_part):
        return None
    full_day = person(full, period) if has_full else np.full(person.count, -1.0)
    part_day = person(part, period) if has_part else np.full(person.count, -1.0)
    days = max_(person("childcare_attending_days_per_month", period.this_year), 0)
    return full_day, part_day, days, person("tx_ccs_care_schedule", period)


def _apply_blended_prices(charges, prices):
    # Complete daily prices replace any aggregate for the same enrollment.
    full_day, part_day, days, schedule = prices
    complete = (
        (schedule == schedule.possible_values.BLENDED)
        & (full_day >= 0)
        & (part_day >= 0)
    )
    gross = _blend_daily_rates(full_day, part_day) * days
    return where(complete, gross, charges), complete


def get_tx_ccs_gross_expenses(spm_unit, period):
    person = spm_unit.members
    raw_annual = _annual_charges(person, period)
    has_annual = ~((raw_annual == 0) & np.signbit(raw_annual))
    initial_annual = max_(raw_annual, 0)
    annual = initial_annual
    monthly = annual / MONTHS_IN_YEAR
    care = ccs_care_months(spm_unit, period)
    for month in period.get_subperiods(MONTH):
        prices = _blended_prices(person, month)
        if prices is not None:
            share = monthly
            if care is not None:
                share = monthly * spm_unit.project(ccs_bill_scale(care, month))
            charges, _ = _apply_blended_prices(share, prices)
            if care is not None:
                in_care = spm_unit.project(care[month.start.month - 1])
                charges = where(in_care, charges, 0)
            annual = annual + (charges - share)
    # Add only unitemized household expenses not already accounted for by
    # person-level annual entries or daily-price overrides.
    spm_unit_total = spm_unit("spm_unit_pre_subsidy_childcare_expenses", period)
    accounted = where(has_annual, max_(initial_annual, annual), annual)
    unitemized = max_(spm_unit_total - spm_unit.sum(accounted), 0)
    return spm_unit.sum(annual) + unitemized


def _blend_daily_rates(full_day, part_day):
    # We infer the school-year weights from TWC's published blended rates.
    weighted_rate = (30 * full_day.astype(float) + 175 * part_day.astype(float)) / 205
    return np.floor(weighted_rate * 100 + 0.5) / 100
