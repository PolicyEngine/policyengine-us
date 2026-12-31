from policyengine_us.model_api import *


class mt_federal_deductions(Variable):
    value_type = float
    entity = TaxUnit
    label = "Federal standard or itemized deduction for Montana"
    documentation = (
        "For display only: the federal standard or itemized deduction as "
        "Montana's return reports it. mt_taxable_income_joint does not read "
        "this variable. It computes its own deduction term from "
        "taxable_income_deductions, which also keeps the qualified business "
        "income deduction (added back) and the Schedule 1-A deductions in the "
        "federal base."
    )
    unit = USD
    definition_period = YEAR
    reference = (
        "https://mca.legmt.gov/bills/mca/title_0150/chapter_0300/part_0210/section_0200/0150-0300-0210-0200.html",
        "https://revenue.mt.gov/files/forms/Montana-Individual-Income-Tax-Return-Form-2-Instructions/2024_Montana_Individual_Income_Tax_Return_Form_2_Instructions.pdf#page=15",
        # PDF pages 5, 13
        "https://revenue.mt.gov/files/forms/Montana-Individual-Income-Tax-Return-Form-2-Instructions/2025_Montana_Individual_Income_Tax_Return_Form_2_Instructions.pdf#page=5",
        # PDF pages 5, 12
        "https://revenue.mt.gov/files/forms/Montana-Individual-Income-Tax-Return-Form-2-Instructions/2026_Montana_Individual_Income_Tax_Return_Form_2_Instructions.pdf#page=5",
        "https://revenue.mt.gov/files/Forms/Montana-Individual-Income-Tax-Return-Form-2/2026_Montana_Individual_Income_Tax_Return_Form_2.pdf#page=1",
    )
    defined_for = StateCode.MT

    def formula_2024(tax_unit, period, parameters):
        itemizes = tax_unit("tax_unit_itemizes", period)
        # Use the full allowed federal amount after federal limitations,
        # including any claim of right deduction, and the federal election.
        # The federal itemized aggregate includes wagering losses once.
        itemized = tax_unit("itemized_taxable_income_deductions", period)
        standard = tax_unit("standard_deduction", period)
        non_itemizer_charity = tax_unit(
            "charitable_deduction_for_non_itemizers", period
        )
        # This display isolates standard/itemized deductions. The taxable-
        # income formula reads the actual federal base, adds QBI back, and
        # keeps Schedule 1-A deductions in that base without deducting them twice.
        federal_deduction = where(itemizes, itemized, standard + non_itemizer_charity)
        # In 2024 Worksheet A reduces the line 2 deduction by the addback.
        # From 2025 line 2 takes the federal deduction unreduced, and the
        # addback is a Schedule I addition after the line 3 floor.
        p = parameters(period).gov.states.mt.tax.income.deductions.itemized
        add_back = tax_unit("mt_state_income_tax_itemized_add_back", period)
        return max_(
            0, federal_deduction - add_back * p.state_income_tax_add_back_before_floor
        )

    def formula_2026(tax_unit, period, parameters):
        # From 2026, Form 2 line 2 takes only Form 1040 line 12e, the
        # standard or itemized deduction. The non-itemizer charitable
        # deduction (Form 1040 line 12f) moves to line 3 with the
        # Schedule 1-A deductions.
        itemizes = tax_unit("tax_unit_itemizes", period)
        itemized = tax_unit("itemized_taxable_income_deductions", period)
        standard = tax_unit("standard_deduction", period)
        federal_deduction = where(itemizes, itemized, standard)
        p = parameters(period).gov.states.mt.tax.income.deductions.itemized
        add_back = tax_unit("mt_state_income_tax_itemized_add_back", period)
        return max_(
            0, federal_deduction - add_back * p.state_income_tax_add_back_before_floor
        )
