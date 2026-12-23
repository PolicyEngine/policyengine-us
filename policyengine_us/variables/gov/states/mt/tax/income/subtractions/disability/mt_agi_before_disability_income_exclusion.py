from policyengine_us.model_api import *


class mt_agi_before_disability_income_exclusion(Variable):
    value_type = float
    entity = TaxUnit
    label = "Montana adjusted gross income before the disability income exclusion"
    documentation = (
        "The spouses' combined federal adjusted gross income plus Montana "
        "additions less the other Montana subtractions, which former MCA "
        "15-30-2110(10) compares with $15,000 to reduce the disability income "
        "exclusion. The Social Security adjustment is left out because it is "
        "figured from Montana adjusted gross income after this exclusion."
    )
    unit = USD
    definition_period = YEAR
    defined_for = StateCode.MT
    reference = (
        # Former MCA 15-30-2110(10) (2021): "If the adjusted gross income
        # before this exclusion exceeds $15,000, the excess reduces the
        # exclusion by an equal amount"; for married individuals the limit
        # is "determined with respect to the spouses on their combined
        # adjusted gross income."
        "https://mca.legmt.gov/bills/2022/mca/title_0150/chapter_0300/part_0210/section_0100/0150-0300-0210-0100.html",
        # 2022 Form 2 instructions, Subtractions Schedule line 32 worksheet,
        # lines 5-8
        "https://revenuefiles.mt.gov/files/Forms/Montana-Individual-Income-Tax-Return-Form-2-Instructions/2022_Montana_Individual_Income_Tax_Return_Form_2_Instructions.pdf#page=31",
    )

    def formula(tax_unit, period, parameters):
        p = parameters(period).gov.states.mt.tax.income.subtractions
        person = tax_unit.members
        on_return = person("is_tax_unit_head_or_spouse", period)
        # Worksheet line 6 starts from federal adjusted gross income.
        agi = add(tax_unit, period, ["adjusted_gross_income_person"])
        # Line 7 adds Montana additions.
        additions = tax_unit.sum(person("mt_additions", period) * on_return)
        # Line 5: the Montana subtractions other than this exclusion,
        # including the partial pension, annuity, and IRA income exemption
        # and the joint 529 tuition subtraction election (former MCA
        # 15-30-2110(11)(a), taken here as on a joint return).
        other_sources = [
            source
            for source in p.subtractions
            if source != "mt_disability_income_exclusion_person"
        ]
        other_subtractions = max_(add(person, period, other_sources), 0)
        subtractions = tax_unit.sum(other_subtractions * on_return)
        if "mt_tuition_subtraction_person" in other_sources:
            subtractions = (
                subtractions
                + tax_unit("mt_tuition_subtraction", period)
                - tax_unit.sum(
                    person("mt_tuition_subtraction_person", period) * on_return
                )
            )
        subtractions = subtractions + tax_unit("mt_pension_exemption_joint", period)
        # Line 8 combines the spouses' amounts.
        return agi + additions - subtractions
