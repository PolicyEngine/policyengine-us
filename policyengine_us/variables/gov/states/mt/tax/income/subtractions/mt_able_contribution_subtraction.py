from policyengine_us.model_api import *


class mt_able_contribution_subtraction(Variable):
    value_type = float
    entity = Person
    label = "Montana ABLE account contribution subtraction"
    unit = USD
    definition_period = YEAR
    documentation = (
        "Form 2, Schedule I, Part I, ABLE account deposits (line 18 in 2026). "
        "The subtraction belongs to the return, so the tax unit head carries "
        "it. Only the head's and spouse's contributions count; a dependent's "
        "own contributions belong on the dependent's return. "
        "able_contributions_person does not record who owns the account, so "
        "the model treats every contribution as made to an account that "
        "qualifies."
    )
    reference = (
        # MCA 15-30-2120(6)(a)
        "https://mca.legmt.gov/bills/mca/title_0150/chapter_0300/part_0210/section_0200/0150-0300-0210-0200.html",
        # 2023 MCA 15-30-2120(6)(a): the spouses' election to split contributions
        "https://mca.legmt.gov/bills/2023/mca/title_0150/chapter_0300/part_0210/section_0200/0150-0300-0210-0200.html",
        "https://revenue.mt.gov/files/forms/Montana-Individual-Income-Tax-Return-Form-2-Instructions/2024_Montana_Individual_Income_Tax_Return_Form_2_Instructions.pdf#page=27",
        "https://revenue.mt.gov/files/forms/Montana-Individual-Income-Tax-Return-Form-2-Instructions/2025_Montana_Individual_Income_Tax_Return_Form_2_Instructions.pdf#page=26",
        "https://revenue.mt.gov/files/forms/Montana-Individual-Income-Tax-Return-Form-2-Instructions/2026_Montana_Individual_Income_Tax_Return_Form_2_Instructions.pdf#page=26",
    )
    defined_for = StateCode.MT

    def formula_2024(person, period, parameters):
        p = parameters(period).gov.states.mt.tax.income.subtractions.able
        tax_unit = person.tax_unit
        contributions = max_(
            tax_unit_non_dep_sum("able_contributions_person", tax_unit, period), 0
        )
        # Candidate: us-mt:able-2024-spousal-split-election
        # A joint return caps the spouses' combined contributions. For 2024
        # the spouses' election to treat half of the total as made by each
        # spouse gives the same result.
        filing_status = tax_unit("filing_status", period)
        subtraction = min_(contributions, p.cap[filing_status])
        return person("is_tax_unit_head", period) * subtraction
