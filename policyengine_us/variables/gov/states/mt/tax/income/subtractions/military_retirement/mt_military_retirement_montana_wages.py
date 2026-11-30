from policyengine_us.model_api import *


class mt_military_retirement_montana_wages(Variable):
    value_type = float
    entity = Person
    label = "Wages for work in Montana for the working military retiree exemption"
    definition_period = YEAR
    unit = USD
    default_value = -1
    documentation = (
        "Enter the current year's wages, salaries, tips and other compensation "
        "for services performed in Montana. Enter zero if all services were "
        "performed outside Montana. A negative amount means no entry, so "
        "the estimate uses federal wages."
    )
    reference = "https://archive.legmt.gov/bills/mca/title_0150/chapter_0300/part_0210/section_0200/0150-0300-0210-0200.html"
    defined_for = StateCode.MT
