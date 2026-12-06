from policyengine_us.model_api import *


class mt_subtractions(Variable):
    value_type = float
    entity = Person
    label = "Montana income subtractions"
    documentation = (
        "Subtractions from federal adjusted gross income through 2023 and from "
        "federal taxable income from 2024."
    )
    unit = USD
    definition_period = YEAR
    reference = (
        "https://revenuefiles.mt.gov/files/Forms/Montana-Individual-Income-Tax-Return-Form-2/2022_Montana_Individual_Income_Tax_Return_Form_2.pdf#page=5",
        # MCA 15-30-2120(3) governs the subtractions from 2024.
        "https://mca.legmt.gov/bills/mca/title_0150/chapter_0300/part_0210/section_0200/0150-0300-0210-0200.html",
    )
    defined_for = StateCode.MT

    def formula(person, period, parameters):
        p = parameters(period).gov.states.mt.tax.income.subtractions
        total_subtractions = add(person, period, p.subtractions)
        # Prevent negative subtractions from acting as additions
        return max_(0, total_subtractions)
