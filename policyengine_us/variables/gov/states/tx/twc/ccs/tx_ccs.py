from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.tx.twc.ccs.payment.tx_ccs_payment_rate import (
    get_tx_ccs_daily_rate,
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
        capped_expense = min_(total_expense, spm_unit.sum(caps))

        simulation = spm_unit.simulation
        has_itemized_charges = has_input_for_period(
            simulation, "pre_subsidy_childcare_expenses", period.this_year
        )
        has_blended_charges = has_input_for_period(
            simulation, "tx_ccs_provider_full_day_charge", period
        ) and has_input_for_period(
            simulation, "tx_ccs_provider_part_day_charge", period
        )

        if has_itemized_charges or has_blended_charges:
            charges = (
                max_(person("pre_subsidy_childcare_expenses", period.this_year), 0)
                / MONTHS_IN_YEAR
                if has_itemized_charges
                else np.zeros_like(caps)
            )
            itemized = charges > 0
            capped_charges = min_(charges, caps)

            if has_blended_charges:
                full_day = person("tx_ccs_provider_full_day_charge", period)
                part_day = person("tx_ccs_provider_part_day_charge", period)
                schedule = person("tx_ccs_care_schedule", period)
                schedules = schedule.possible_values
                itemized_blend = (
                    (schedule == schedules.BLENDED) & (full_day >= 0) & (part_day >= 0)
                )
                full_day_schedule = schedules.encode(
                    np.full(schedule.shape, schedules.FULL_TIME.index)
                )
                part_day_schedule = schedules.encode(
                    np.full(schedule.shape, schedules.PART_TIME.index)
                )
                full_day_cap = get_tx_ccs_daily_rate(
                    person, period, parameters, full_day_schedule
                )
                part_day_cap = get_tx_ccs_daily_rate(
                    person, period, parameters, part_day_schedule
                )
                days = max_(
                    person("childcare_attending_days_per_month", period.this_year), 0
                )
                blended_charge = _blend_daily_rates(full_day, part_day) * days
                # 40 TAC §809.21(c) caps each component before weighting it.
                blended_payment = (
                    _blend_daily_rates(
                        min_(full_day, full_day_cap), min_(part_day, part_day_cap)
                    )
                    * days
                )
                charges = where(itemized_blend, blended_charge, charges)
                capped_charges = where(
                    itemized_blend, min_(blended_payment, caps), capped_charges
                )
                itemized = itemized | itemized_blend

            # Apply the reported remainder only against caps without itemized charges.
            unitemized_expense = max_(total_expense - spm_unit.sum(charges), 0)
            unitemized_cap = spm_unit.sum(where(itemized, 0, caps))
            capped_expense = spm_unit.sum(capped_charges) + min_(
                unitemized_expense, unitemized_cap
            )

        copay = spm_unit("tx_ccs_copay", period)
        return max_(capped_expense - copay, 0)


def _blend_daily_rates(full_day, part_day):
    # These school-year weights reproduce TWC's published blended rates.
    weighted_rate = (30 * full_day.astype(float) + 175 * part_day.astype(float)) / 205
    return np.floor(weighted_rate * 100 + 0.5) / 100
