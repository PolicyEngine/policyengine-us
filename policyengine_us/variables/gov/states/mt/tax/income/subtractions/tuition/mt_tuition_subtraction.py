from policyengine_us.model_api import *


class mt_tuition_subtraction(Variable):
    value_type = float
    entity = TaxUnit
    label = "Montana tuition subtraction"
    unit = USD
    documentation = (
        "Family education savings account subtraction on the return. Before "
        "2025 each spouse subtracts up to the individual cap for their own "
        "contributions; from 2025 a joint return caps both spouses' "
        "contributions together."
    )
    definition_period = YEAR
    reference = (
        # MCA 15-30-2120(5)(a) and (11).
        "https://mca.legmt.gov/bills/mca/title_0150/chapter_0300/part_0210/section_0200/0150-0300-0210-0200.html",
        # HB 845 (2025 Mont. Laws ch. 734), sections 1 and 5.
        "https://archive.legmt.gov/content/Sessions/69th/Contractor_index/CH0734.pdf#page=5",
        "https://revenuefiles.mt.gov/files/Forms/Montana-Individual-Income-Tax-Return-Form-2-Instructions/2025_Montana_Individual_Income_Tax_Return_Form_2_Instructions.pdf#page=26",
    )
    defined_for = StateCode.MT

    def formula(tax_unit, period, parameters):
        return add(tax_unit, period, ["mt_tuition_subtraction_person"])

    def formula_2025(tax_unit, period, parameters):
        # HB 845 replaced the per-spouse cap with a single cap on the
        # spouses' combined contributions on a joint return.
        p = parameters(period).gov.states.mt.tax.income.subtractions.tuition
        person = tax_unit.members
        head_or_spouse = person("is_tax_unit_head_or_spouse", period)
        contributions = tax_unit.sum(
            person("investment_in_529_plan_indv", period) * head_or_spouse
        )
        filing_status = tax_unit("filing_status", period)
        joint = filing_status == filing_status.possible_values.JOINT
        cap = where(joint, p.joint_cap, p.cap)
        return min_(contributions, cap)
