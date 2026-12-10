from policyengine_us.model_api import *

RECEIPT_INPUTS = ("receives_tanf", "is_tanf_enrolled")
FULL_DISREGARD_MONTHS = 4
FLAT_DISREGARD_MONTHS = 8
RESET_MONTHS = 12


class de_tanf_earned_income_disregard_month(Variable):
    value_type = int
    entity = Person
    label = "Month of the Delaware TANF earned income disregard schedule"
    documentation = (
        "Months 1–4 use the full disregard, months 5–12 use only the flat "
        "disregard, and month 13 represents exhaustion. The estimate uses "
        "reported TANF months and wages after the work expense. Supply the "
        "current month of the schedule when records are incomplete or a "
        "one-month extra-paycheck suspension pauses the one-third disregard."
    )
    definition_period = MONTH
    reference = "https://archive.regulations.delaware.gov/AdminCode/title16/Department%20of%20Health%20and%20Social%20Services/Division%20of%20Social%20Services/Delaware%20Social%20Services%20Manual/4000.pdf#page=5"
    defined_for = StateCode.DE

    def formula(person, period, parameters):
        simulation = person.simulation
        history = {
            name: {
                month
                for month in simulation.get_holder(name).get_input_periods(
                    simulation.branch_name
                )
                if month.unit == MONTH
                and month.size == 1
                and month.start < period.start
            }
            for name in RECEIPT_INPUTS
        }
        reported_months = set.union(*history.values())
        if not reported_months:
            return 1

        consecutive = np.zeros(person.count, dtype=int)
        flat_start = np.full(person.count, -1, dtype=int)
        last_receipt = np.full(person.count, -1, dtype=int)
        month = min(reported_months)
        index = 0
        while month.start < period.start:
            receipt = np.zeros(person.count, dtype=bool)
            for name, months in history.items():
                if month in months:
                    receipt |= person.spm_unit(name, month)
            last_receipt = where(receipt, index, last_receipt)
            if receipt.any():
                work_expense = parameters(
                    month
                ).gov.states.de.dhss.tanf.income.deductions.work_expense
                enough_wages = person("tanf_gross_earned_income", month) > work_expense
            else:
                enough_wages = False

            consecutive = where(
                (flat_start < 0) & receipt & enough_wages, consecutive + 1, 0
            )
            flat_start = where(
                consecutive == FULL_DISREGARD_MONTHS, index + 1, flat_start
            )
            index += 1
            reset = (index - flat_start >= FLAT_DISREGARD_MONTHS) & (
                index - 1 - last_receipt >= RESET_MONTHS
            )
            flat_start = where(reset, -1, flat_start)
            month = month.offset(1)

        return where(
            flat_start < 0,
            consecutive + 1,
            FULL_DISREGARD_MONTHS + 1 + min_(index - flat_start, FLAT_DISREGARD_MONTHS),
        )
