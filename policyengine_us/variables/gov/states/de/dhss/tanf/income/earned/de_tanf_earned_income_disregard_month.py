from policyengine_us.model_api import *


class de_tanf_earned_income_disregard_month(Variable):
    value_type = int
    entity = Person
    label = "Month of the Delaware TANF earned income disregard cycle"
    definition_period = MONTH
    defined_for = StateCode.DE
    reference = "https://archive.regulations.delaware.gov/AdminCode/title16/Department%20of%20Health%20and%20Social%20Services/Division%20of%20Social%20Services/Delaware%20Social%20Services%20Manual/4000.pdf#page=5"
    documentation = (
        "Months 1 to 4 allow the flat and percentage disregards. Months "
        "5 to 12 allow only the flat disregard. Month 13 means exhausted. "
        "Uses recorded monthly TANF receipt, wages and suspensions. Supply "
        "the month directly to advance it through December. Without a "
        "record or receipt history, zero allows both disregards."
    )

    def formula(person, period, parameters):
        simulation = person.simulation
        holder = simulation.get_holder("de_tanf_earned_income_disregard_month")
        entered = holder.get_input_periods(simulation.branch_name)
        previous = max(
            (
                m
                for m in entered
                if m.unit == MONTH
                and m.start.year == period.start.year
                and m.start < period.start
            ),
            default=None,
        )
        explicit = np.zeros(person.count, dtype=int)
        if previous is not None:
            value = person("de_tanf_earned_income_disregard_month", previous)
            explicit = where(
                value > 0, value + period.start.month - previous.start.month, 0
            )

        receipt_months = {
            month
            for name in ("is_tanf_enrolled", "receives_tanf")
            for month in simulation.get_holder(name).get_input_periods(
                simulation.branch_name
            )
            if month.unit == MONTH and month.start < period.start
        }
        months_used = np.zeros(person.count, dtype=int)
        if not receipt_months:
            return explicit

        disregard = parameters(
            period
        ).gov.states.de.dhss.tanf.income.deductions.earned_income_disregard

        suspension_months = set(
            simulation.get_holder(
                "de_tanf_earned_income_disregard_suspended"
            ).get_input_periods(simulation.branch_name)
        )
        has_receipt = np.zeros(person.count, dtype=bool)
        no_receipt_months = np.zeros_like(months_used)
        last_wages_above_allowance = np.zeros(person.count, dtype=bool)
        month = min(receipt_months)
        while month.start < period.start:
            received = (
                (
                    person.spm_unit("is_tanf_enrolled", month)
                    | person.spm_unit("receives_tanf", month)
                )
                if month in receipt_months
                else np.zeros(person.count, dtype=bool)
            )
            has_receipt |= received
            suspended = (
                person.spm_unit("de_tanf_earned_income_disregard_suspended", month)
                if month in suspension_months
                else np.zeros_like(received)
            )
            if month in receipt_months:
                work_expense = parameters(
                    month
                ).gov.states.de.dhss.tanf.income.deductions.work_expense
                wages = person("de_tanf_gross_earned_income", month)
                wages_above_allowance = wages > work_expense
                denied = person("de_tanf_earned_income_disregard_denied", month)
                qualifies = received & (
                    wages_above_allowance | (denied & last_wages_above_allowance)
                )
                last_wages_above_allowance = received & wages_above_allowance
            else:
                qualifies = received
                last_wages_above_allowance = received

            # The flat-only phase advances with calendar time, including gaps.
            months_used = where(
                months_used >= disregard.percentage_months,
                min_(months_used + 1, disregard.flat_months),
                where(suspended, months_used, where(qualifies, months_used + 1, 0)),
            )
            no_receipt_months = where(received & ~suspended, 0, no_receipt_months + 1)
            months_used = where(no_receipt_months >= 12, 0, months_used)
            month = month.offset(1, MONTH)

        return where((explicit > 0) | ~has_receipt, explicit, months_used + 1)
