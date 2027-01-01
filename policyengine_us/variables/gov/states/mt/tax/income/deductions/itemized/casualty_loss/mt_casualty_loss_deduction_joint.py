from policyengine_us.model_api import *
from policyengine_us.variables.household.expense.tax.casualty_loss_from_declared_disaster import (
    filers_loss_from_declared_disaster,
)


class mt_casualty_loss_deduction_joint(Variable):
    value_type = float
    entity = TaxUnit
    label = "Montana casualty and theft loss deduction on a joint return"
    unit = USD
    definition_period = YEAR
    documentation = """
    PolicyEngine treats the head's and spouse's combined reported losses as one casualty and applies one per-casualty reduction.
    Taxpayers apply separate reductions to distinct events, which the
    available inputs cannot represent. From 2018 to 2023 only the part entered
    in casualty_loss_from_declared_disaster counts, and a loss without that
    entry counts for nothing.
    """
    reference = (
        # MCA § 15-30-2131(1)(a) (2021)
        "https://mca.legmt.gov/bills/2022/mca/title_0150/chapter_0300/part_0210/section_0310/0150-0300-0210-0310.html",
        # 2015 Form 2, Schedule III line 20; PDF pages 27, 30
        "https://revenue.mt.gov/files/Forms/Montana-Individual-Income-Tax-Return-Form-2-Instructions/2015_Montana_Individual_Income_Tax_Return_Form_2_Instructions.pdf#page=30",
        # 2017 Form 2, Schedule III line 20; PDF pages 27, 30
        "https://revenue.mt.gov/files/Forms/Montana-Individual-Income-Tax-Return-Form-2-Instructions/2017_Montana_Individual_Income_Tax_Return_Form_2_Instructions.pdf#page=30",
        # 2018 Form 2, Itemized Deductions Schedule, line 15
        "https://revenue.mt.gov/files/Forms/Montana-Individual-Income-Tax-Return-Form-2-Instructions/2018_Montana_Individual_Income_Tax_Return_Form_2_Instructions.pdf#page=29",
        # PDF pages 35-36
        "https://revenue.mt.gov/files/forms/Montana-Individual-Income-Tax-Return-Form-2-Instructions/2022_Montana_Individual_Income_Tax_Return_Form_2_Instructions.pdf#page=35",
        # 2022 Form 4684, lines 10-12 and 17; IRS Publication 547, $100 Rule
        "https://www.irs.gov/pub/irs-prior/f4684--2022.pdf#page=1",
        "https://www.irs.gov/pub/irs-prior/p547--2022.pdf#page=10",
    )
    defined_for = StateCode.MT

    def formula(tax_unit, period, parameters):
        p = parameters(period).gov.states.mt.tax.income.deductions.itemized
        if not p.casualty_loss.applies:
            return 0
        # The return figures its loss as on federal Form 4684 (lines 10-18),
        # using its Montana adjusted gross income in place of federal adjusted
        # gross income.
        # From 2018 to 2023, Montana taxpayers may deduct only federally declared
        # disaster losses. The Department of Revenue states this at line 15 of
        # its Form 2 instructions: PDF page 29 for 2018, 34 for 2019, 31 for
        # 2020, 34 for 2021, 35 for 2022 and 39 for 2023. Each filer reports
        # that part of the loss in casualty_loss_from_declared_disaster.
        p_casualty = parameters(period).gov.irs.deductions.itemized.casualty
        # A joint return is one individual for the $100 rule. The model records
        # one loss amount per person, not separate casualty events, so the
        # return's losses are treated as one casualty and the $100 reduction
        # (Form 4684 line 11) applies once.
        # Only the owner of the property claims the loss. A dependent's loss
        # belongs on the dependent's own return, as the dependent's income does:
        # adjusted_gross_income_person, and so Montana AGI, leaves it out.
        agi = tax_unit("mt_agi_joint", period)
        if p_casualty.active:
            loss = tax_unit_non_dep_add(tax_unit, period, ["casualty_loss"])
        else:
            # Line 15 from 2018 to 2023. A loss without a stated part from a
            # declared disaster keeps counting for nothing.
            loss = filers_loss_from_declared_disaster(
                tax_unit, period, count_if_not_stated=False
            )
            # A negative income gives no floor and adds nothing to the loss.
            agi = max_(agi, 0)
        reduced_loss = max_(loss - p_casualty.per_casualty_reduction, 0)
        return max_(reduced_loss - agi * p_casualty.floor, 0)
