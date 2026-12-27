from policyengine_us.model_api import *


class mt_disability_income_exclusion_person(Variable):
    value_type = float
    entity = Person
    label = "Montana disability income exclusion for each person"
    documentation = (
        "Taxable disability benefits of a person eligible for the exclusion, up "
        "to the annual cap, less the spouses' combined adjusted gross income "
        "before the exclusion above $15,000 (former MCA 15-30-2110(10)). Spouses "
        "may allocate the reduced exclusion as they wish; the model allocates "
        "it in proportion to each spouse's capped benefits. The statute allows "
        "up to $100 a week of benefits; the model applies the annual cap, 52 "
        "weeks at $100, without counting weeks of benefits. Repealed from 2024."
    )
    defined_for = "mt_disability_income_exclusion_eligible_person"
    unit = USD
    definition_period = YEAR
    reference = (
        # 2022 Form 2 instructions, Subtractions Schedule line 32 worksheet
        "https://revenuefiles.mt.gov/files/Forms/Montana-Individual-Income-Tax-Return-Form-2-Instructions/2022_Montana_Individual_Income_Tax_Return_Form_2_Instructions.pdf#page=31",
        # Former MCA 15-30-2110(10) (2021 edition): "up to $100 a week"; "If
        # the adjusted gross income before this exclusion exceeds $15,000,
        # the excess reduces the exclusion by an equal amount."
        "https://mca.legmt.gov/bills/2022/mca/title_0150/chapter_0300/part_0210/section_0100/0150-0300-0210-0100.html",
        # 2021 Mont. Laws ch. 503 (SB 399): section 65 repeals 15-30-2110,
        # MCA, which held the exclusion; section 70(1) applies the repeal to
        # tax years beginning after December 31, 2023.
        # PDF pages 68, 70
        "https://archive.legmt.gov/content/Publications/sales/2021SessionLaws_V3_ERRATA-VERSION.pdf#page=68",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.states.mt.tax.income.subtractions.disability_income
        eligible = person("mt_disability_income_exclusion_eligible_person", period)
        # Worksheet lines 1-3: taxable disability benefits up to the annual
        # cap. Not modelled: the weekly limit for fewer than 52 weeks of
        # benefits (tracked in rulespec-us#1741).
        benefits = person("taxable_disability_benefits", period)
        capped_benefits = eligible * min_(p.cap, benefits)
        # Line 4: the spouses' combined amount.
        total_capped_benefits = person.tax_unit.sum(capped_benefits)
        # Lines 5-10: combined adjusted gross income before the exclusion
        # above $15,000.
        agi = person.tax_unit("mt_agi_before_disability_income_exclusion", period)
        excess_agi = max_(agi - p.reduction_threshold, 0)
        # Line 11: the combined exclusion, allocated in proportion to each
        # spouse's line 3 amount.
        total_exclusion = max_(total_capped_benefits - excess_agi, 0)
        share = np.divide(
            capped_benefits,
            total_capped_benefits,
            out=np.zeros_like(capped_benefits),
            where=total_capped_benefits > 0,
        )
        # Repealed from 2024 (2021 Mont. Laws ch. 503, sections 65 and 70(1)),
        # even for a person whose eligibility is supplied as an input.
        return p.in_effect * total_exclusion * share
