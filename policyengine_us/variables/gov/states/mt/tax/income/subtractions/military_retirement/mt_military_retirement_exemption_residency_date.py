from policyengine_us.model_api import *


class mt_military_retirement_exemption_residency_date(Variable):
    value_type = date
    entity = Person
    label = "Date the person became a Montana resident"
    definition_period = ETERNITY
    default_value = date.min
    documentation = (
        "Form WMRE Part I. Leave it out for a person who has always lived in Montana."
    )
    reference = (
        "https://archive.legmt.gov/bills/mca/title_0150/chapter_0300/part_0210/section_0200/0150-0300-0210-0200.html",
        "https://revenue.mt.gov/files/Forms/Montana-Working-Military-Retirement-and-Survivor-Benefit-Exemption.pdf#page=1",
    )
