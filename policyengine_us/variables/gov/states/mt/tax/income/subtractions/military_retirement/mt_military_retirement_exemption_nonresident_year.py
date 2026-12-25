from policyengine_us.model_api import *


class mt_military_retirement_exemption_nonresident_year(Variable):
    value_type = int
    entity = Person
    label = (
        "Year the person left Montana after claiming the military retirement exemption"
    )
    definition_period = ETERNITY
    default_value = 0
    documentation = (
        "The first tax year the person became a nonresident after claiming the "
        "exemption. MCA 15-30-2120(9) bars later claims, even after a return "
        "to Montana. Zero means no such move."
    )
    reference = (
        "https://archive.legmt.gov/bills/mca/title_0150/chapter_0300/part_0210/section_0200/0150-0300-0210-0200.html",
        "https://revenue.mt.gov/files/Forms/Montana-Working-Military-Retirement-and-Survivor-Benefit-Exemption.pdf#page=2",
    )
