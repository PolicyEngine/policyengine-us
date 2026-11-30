from policyengine_us.model_api import *


class ak_atap_countable_earned_income_person(Variable):
    value_type = float
    entity = Person
    label = "Alaska ATAP countable earned income per person"
    unit = USD
    definition_period = MONTH
    reference = "https://www.akleg.gov/basis/aac.asp?media=print&secStart=7.45.480&secEnd=7.45.480"
    defined_for = StateCode.AK

    def formula(person, period, parameters):
        p = parameters(period).gov.states.ak.dpa.atap.income
        gross_earned = person("tanf_gross_earned_income", period)
        is_enrolled = person.spm_unit("is_tanf_enrolled", period)

        new_applicant_countable = max_(
            gross_earned - p.deductions.initial_work_deduction, 0
        )

        after_flat = max_(gross_earned - p.work_incentive.flat, 0)
        rate = p.work_incentive.rate
        later_rates = p.work_incentive.later_rates
        if later_rates.thresholds and is_enrolled.any():
            simulation = person.simulation
            # Count supplied monthly history so carried-forward enrollment
            # does not create additional months of receipt.
            prior_months = {
                month
                for variable in ("is_tanf_enrolled", "receives_tanf")
                for month in simulation.get_holder(variable).get_input_periods(
                    simulation.branch_name
                )
                if month.unit == MONTH
                and month.size == 1
                and month.start < period.start
            }
            first_later_threshold = later_rates.thresholds[0]
            if len(prior_months) >= first_later_threshold:
                months_with_earnings = person.filled_array(0, dtype=int)
                for month in sorted(prior_months):
                    enrolled = person.spm_unit("is_tanf_enrolled", month)
                    if enrolled.any():
                        earned = person("tanf_gross_earned_income", month)
                        months_with_earnings += enrolled & (earned > 0)

                rate = where(
                    months_with_earnings >= first_later_threshold,
                    later_rates.calc(months_with_earnings),
                    rate,
                ).astype(after_flat.dtype)

        percent_disregard = after_flat * rate
        continuing_countable = max_(
            gross_earned - p.work_incentive.flat - percent_disregard, 0
        )
        return where(is_enrolled, continuing_countable, new_applicant_countable)
