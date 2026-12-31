from policyengine_us.model_api import *


class mt_tuition_subtraction(Variable):
    value_type = float
    entity = TaxUnit
    label = "Montana tuition subtraction"
    unit = USD
    documentation = (
        "Family education savings account subtraction on the return. A joint "
        "return caps both spouses' contributions together: before 2025 at "
        "twice the individual cap, since spouses could elect to treat half of "
        "their total contributions as made by each spouse, and from 2025 at "
        "the joint return cap. "
        "An amount entered for the whole return in investment_in_529_plan "
        "counts if nobody on the return has an amount in "
        "investment_in_529_plan_indv. Enter only what the taxpayer and the "
        "spouse paid into an account that one of them owns, or that their "
        "child or stepchild who lives in Montana owns."
    )
    definition_period = YEAR
    reference = (
        # Former MCA 15-30-2110(11)(a) (2017).
        "https://leg.mt.gov/bills/2017/mca/title_0150/chapter_0300/part_0210/section_0100/0150-0300-0210-0100.html",
        # MCA 15-30-2120(5)(a) and (11).
        "https://mca.legmt.gov/bills/mca/title_0150/chapter_0300/part_0210/section_0200/0150-0300-0210-0200.html",
        # HB 845 (2025 Mont. Laws ch. 734), sections 1 and 5.
        "https://archive.legmt.gov/content/Sessions/69th/Contractor_index/CH0734.pdf#page=5",
        "https://revenuefiles.mt.gov/files/Forms/Montana-Individual-Income-Tax-Return-Form-2-Instructions/2025_Montana_Individual_Income_Tax_Return_Form_2_Instructions.pdf#page=26",
    )
    defined_for = StateCode.MT

    def formula(tax_unit, period, parameters):
        # A joint return caps the spouses' combined contributions. Before
        # HB 845 the spouses' election to treat half of the total as made by
        # each spouse gives the smaller of the total and twice the individual
        # cap; from 2025 the joint return cap applies directly.
        p = parameters(period).gov.states.mt.tax.income.subtractions.tuition
        person = tax_unit.members
        head_or_spouse = person("is_tax_unit_head_or_spouse", period)
        amounts = person("investment_in_529_plan_indv", period)
        contributions = tax_unit.sum(amounts * head_or_spouse)
        if period.start.year >= 2017:
            # Even a dependent's contribution may be part of the return total.
            total = max_(tax_unit("investment_in_529_plan", period), 0)
            contributions = where(tax_unit.any(amounts != 0), contributions, total)
        filing_status = tax_unit("filing_status", period)
        joint = filing_status == filing_status.possible_values.JOINT
        cap = where(joint, p.joint_cap, p.cap)
        return min_(contributions, cap)
