from policyengine_us.model_api import *


class va_ccsp_reimbursable_days(Variable):
    value_type = float
    entity = Person
    label = "Virginia CCSP reimbursable days in the month"
    documentation = (
        "Total payable days in one month, including attendance and any "
        "authorized reimbursable absences or provider closures. The default of "
        "-1 means no entry, and the program then counts the person's average "
        "monthly attendance. A number entered for a year holds for each month. "
        "A number entered for one month counts for that month only, unless "
        "the same person also has a number for the year. Then the month's "
        "number lasts until the next entered month or year end. For isolated "
        "exceptions to an annual schedule, enter all twelve months instead."
    )
    definition_period = MONTH
    unit = "days"
    # A yearly entry holds for each month and is not divided by twelve.
    quantity_type = STOCK
    default_value = -1
    defined_for = StateCode.VA
    reference = (
        "https://law.lis.virginia.gov/admincode/title8/agency20/chapter790/section80/",
        # PDF page 85
        "https://ris.dls.virginia.gov/uploads/22VAC40/dibr/VDOE%20Child%20Care%20Program%20Guidance%20Manual%205.3.2023-20240822104447.pdf#page=85",
    )

    # Month-only entries stand alone. With a year too, each change lasts
    # until the next entered month or year end.
    def calculate_output(simulation, variable_name, period):
        return simulation.calculate(variable_name, period)


def payable_days(person, period):
    """Each person's entered days, or average attendance without an entry."""
    entered = person("va_ccsp_reimbursable_days", period)
    attended = person("childcare_attending_days_per_month", period.this_year)
    return where(entered >= 0, entered, attended)
