from policyengine_us.model_api import *


class is_mt_qualified_volunteer_firefighter_or_emergency_care_provider(Variable):
    value_type = bool
    entity = Person
    label = (
        "Qualified Montana volunteer firefighter or volunteer emergency care provider"
    )
    documentation = (
        "Whether the person meets MCA 15-30-2120(10) for the whole tax year: "
        "a volunteer firefighter (19-17-102) or volunteer emergency care provider "
        "(50-6-202) who was an active, nonpaid member of the same volunteer fire "
        "company or emergency medical service for the entire calendar year and "
        "completed the required training hours."
    )
    definition_period = YEAR
    defined_for = StateCode.MT
    reference = (
        "https://mca.legmt.gov/bills/mca/title_0150/chapter_0300/part_0210/section_0200/0150-0300-0210-0200.html",
        "https://revenue.mt.gov/files/forms/Montana-Individual-Income-Tax-Return-Form-2-Instructions/2026_Montana_Individual_Income_Tax_Return_Form_2_Instructions.pdf#page=25",
    )
