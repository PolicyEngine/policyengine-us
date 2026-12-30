from policyengine_us.model_api import *


class mt_dependent_exemptions_person(Variable):
    value_type = int
    entity = Person
    label = "Montana dependent exemption for each dependent"
    unit = USD
    definition_period = YEAR
    reference = (
        # Former MCA 15-30-2114(5), 2115(1) and 2116, through 2023.
        "https://mca.legmt.gov/bills/2022/mca/title_0150/chapter_0300/part_0210/section_0140/0150-0300-0210-0140.html",
        "https://mca.legmt.gov/bills/2022/mca/title_0150/chapter_0300/part_0210/section_0150/0150-0300-0210-0150.html",
        "https://mca.legmt.gov/bills/2022/mca/title_0150/chapter_0300/part_0210/section_0160/0150-0300-0210-0160.html",
        "https://www.law.cornell.edu/uscode/text/26/152#c",
        # MCA 15-30-2101(10) (2021): the definition of gross income.
        "http://web.archive.org/web/20220127192023/http://leg.mt.gov/bills/mca/title_0150/chapter_0300/part_0210/section_0010/0150-0300-0210-0010.html",
        "https://regulations.justia.com/states/montana/department-42/chapter-42-15/subchapter-42-15-4/rule-42-15-403/",
        # Form 2 instructions, dependents: 2021 ($2,580), 2022 ($2,710) and
        # 2023 ($2,960).
        "https://revenuefiles.mt.gov/files/Forms/Montana-Individual-Income-Tax-Return-Form-2-Instructions/2021_Montana_Individual_Income_Tax_Return_Form_2_Instructions.pdf#page=13",
        "https://revenue.mt.gov/files/forms/Montana-Individual-Income-Tax-Return-Form-2-Instructions/2022_Montana_Individual_Income_Tax_Return_Form_2_Instructions.pdf#page=14",
        "https://revenue.mt.gov/files/forms/Montana-Individual-Income-Tax-Return-Form-2-Instructions/2023_Montana_Individual_Income_Tax_Return_Form_2_Instructions.pdf#page=16",
    )
    defined_for = StateCode.MT

    def formula(person, period, parameters):
        p = parameters(period).gov.states.mt.tax.income.exemptions

        if p.applies:
            # Only an IRC 152(c) qualifying child bypasses the income limit.
            # A parent or grandparent remains subject to it even if disabled.
            dependent = person("is_tax_unit_dependent", period)
            qualifying_child = person("is_irs_qualifying_child", period)
            # MCA 15-30-2114(5)(a) tests the dependent's own gross income as
            # defined in MCA 15-30-2101(10): federal gross income excluding
            # unemployment compensation, with only taxable Social Security.
            gross_income = person("mt_dependent_gross_income", period)
            # Float32 loss and expense amounts can miss an exact tie.
            difference = np.round(gross_income - p.amount, 2)
            other_dependent = dependent & ~qualifying_child & (difference <= 0)
            # Former MCA 15-30-2116 requires a dependent child with a
            # physician-certified permanent disability of at least 50% of
            # the whole body. No exact input exists, so use is_disabled.
            disabled = person("is_disabled", period)

            eligible_dependent = qualifying_child * (1 + disabled) + other_dependent
            return eligible_dependent * p.amount

        return 0
