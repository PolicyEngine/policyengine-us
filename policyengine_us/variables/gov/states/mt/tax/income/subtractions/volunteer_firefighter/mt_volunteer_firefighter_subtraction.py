from policyengine_us.model_api import *


class mt_volunteer_firefighter_subtraction(Variable):
    value_type = float
    entity = Person
    label = "Montana subtraction for qualified volunteer firefighters and volunteer emergency care providers"
    unit = USD
    definition_period = YEAR
    defined_for = StateCode.MT
    reference = (
        # MCA 15-30-2120(3)(o) and (10)
        "https://mca.legmt.gov/bills/mca/title_0150/chapter_0300/part_0210/section_0200/0150-0300-0210-0200.html",
        "https://revenue.mt.gov/files/forms/Montana-Individual-Income-Tax-Return-Form-2-Instructions/2026_Montana_Individual_Income_Tax_Return_Form_2_Instructions.pdf#page=25",
    )

    def formula(person, period, parameters):
        p = parameters(
            period
        ).gov.states.mt.tax.income.subtractions.volunteer_firefighter
        # The subtraction applies "for each taxpayer", so the head and the
        # spouse on a joint return can each claim it.
        taxpayer = person("is_tax_unit_head_or_spouse", period)
        qualified = person(
            "is_mt_qualified_volunteer_firefighter_or_emergency_care_provider",
            period,
        )
        return taxpayer * qualified * p.amount
