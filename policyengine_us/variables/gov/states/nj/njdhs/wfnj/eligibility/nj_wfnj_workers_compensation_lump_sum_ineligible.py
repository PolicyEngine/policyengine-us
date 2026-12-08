from policyengine_us.model_api import *


class nj_wfnj_workers_compensation_lump_sum_ineligible(Variable):
    value_type = bool
    entity = SPMUnit
    label = "New Jersey WFNJ ineligible due to retroactive workers' compensation"
    definition_period = MONTH
    defined_for = StateCode.NJ
    reference = (
        # N.J.A.C. 10:90-3.18, PDF pages 124-125.
        "https://www.nj.gov/humanservices/notices/documents/rules-and-regulations/NJAC%2010_90%20WORK%20FIRST%20NEW%20JERSEY%20PROGRAM.PDF#page=124",
    )

    def formula(spm_unit, period, parameters):
        simulation = spm_unit.simulation
        award_variable = "nj_wfnj_workers_compensation_lump_sum"
        holder = simulation.get_holder(award_variable)
        ineligible = spm_unit.filled_array(False)

        for receipt in holder.get_input_periods(simulation.branch_name):
            if receipt.unit != MONTH or receipt.start >= period.start:
                continue

            award = spm_unit(award_variable, receipt)
            other_income = spm_unit("nj_wfnj_countable_income", receipt)
            size = spm_unit("nj_wfnj_eligible_unit_size", receipt)
            p = parameters(receipt).gov.states.nj.njdhs.wfnj
            capped_size = min_(size, p.max_household_size)
            payment = p.payment_levels.amount[max_(capped_size, 1)] + (
                (size - capped_size) * p.payment_levels.additional_person
            )
            limit = payment * p.income.lump_sum_payment_level_multiplier
            total = award + other_income
            duration = np.floor_divide(total, limit)

            delay = spm_unit(
                "nj_wfnj_workers_compensation_lump_sum_notice_delayed", receipt
            )
            months_since_receipt = (
                (period.start.year - receipt.start.year) * 12
                + period.start.month
                - receipt.start.month
            )
            months_since_start = months_since_receipt - (1 + delay)
            ineligible |= (
                (size > 0)
                & (award > 0)
                & (total > limit)
                & (months_since_start >= 0)
                & (months_since_start < duration)
            )
        return ineligible
