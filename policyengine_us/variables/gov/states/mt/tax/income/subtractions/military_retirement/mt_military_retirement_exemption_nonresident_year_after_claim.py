from policyengine_us.model_api import *


class mt_military_retirement_exemption_nonresident_year_after_claim(Variable):
    value_type = int
    entity = Person
    label = "First year the Montana military exemption claimant became a nonresident"
    definition_period = ETERNITY
    documentation = (
        "If the taxpayer claimed Form WMRE and then became a nonresident, "
        "enter the first tax year they became a nonresident after the claim. "
        "The taxpayer loses eligibility from that year onward, including "
        "after returning to Montana. Leave at zero if there was no such move "
        "or the year is unknown."
    )
    reference = (
        "https://archive.legmt.gov/bills/mca/title_0150/chapter_0300/part_0210/section_0200/0150-0300-0210-0200.html",
        "https://revenue.mt.gov/files/Forms/Montana-Working-Military-Retirement-and-Survivor-Benefit-Exemption.pdf#page=2",
    )
