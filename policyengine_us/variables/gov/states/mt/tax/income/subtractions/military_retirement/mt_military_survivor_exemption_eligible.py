from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.mt.tax.income.subtractions.military_retirement.mt_military_retirement_exemption_eligible import (
    mt_military_exemption_eligible,
)


class mt_military_survivor_exemption_eligible(Variable):
    value_type = bool
    entity = Person
    label = "Military survivor benefits meet Montana's residency and five-year tests"
    definition_period = YEAR
    documentation = (
        "Without mt_military_survivor_benefits_start_date, this is true for "
        "five years from 2024, or from the year of a later move to Montana. "
        "That overstates the exemption for a person who lived in Montana "
        "before July 2023 but received the benefits before moving there. From "
        "2029 it can understate the exemption for benefits beginning after "
        "2024 while the person is still within the five eligible years. "
        "Eligibility ends after a departure reported in "
        "mt_military_retirement_exemption_nonresident_year."
    )
    reference = (
        "https://archive.legmt.gov/bills/mca/title_0150/chapter_0300/part_0210/section_0200/0150-0300-0210-0200.html",
        "https://archive.legmt.gov/content/Sessions/69th/Contractor_index/CH0586.pdf#page=6",
        "https://revenue.mt.gov/files/Forms/Montana-Working-Military-Retirement-and-Survivor-Benefit-Exemption.pdf#page=2",
    )
    defined_for = StateCode.MT

    def formula(person, period, parameters):
        return mt_military_exemption_eligible(
            person, period, parameters, "mt_military_survivor_benefits_start_date"
        )
