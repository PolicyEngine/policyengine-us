from policyengine_us.model_api import *


class mt_military_retirement_pay_while_resident(Variable):
    value_type = float
    entity = Person
    label = "Taxable military retirement pay received while a Montana resident"
    unit = USD
    definition_period = YEAR
    default_value = -1
    documentation = (
        "For Form WMRE Part II, enter this person's otherwise taxable military "
        "retired pay actually received while a Montana resident in this year. "
        "Enter zero for no receipts. A negative or missing amount leaves the "
        "annual pay uncapped. Do not prorate by months of residence. "
        "This amount also sets the ordinary income ratio on Schedule II "
        "unless mt_schedule_ii_ordinary_income_ratio is entered."
    )
    reference = (
        "https://archive.legmt.gov/bills/mca/title_0150/chapter_0300/part_0210/section_0200/0150-0300-0210-0200.html",  # (3)(n), (8), (9)
        "https://revenue.mt.gov/files/Forms/Montana-Working-Military-Retirement-and-Survivor-Benefit-Exemption.pdf#page=3",
    )

    def formula(person, period, parameters):
        # A move-year entry must not carry into the next tax year.
        return person.filled_array(-1)
