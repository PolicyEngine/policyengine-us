from policyengine_us.model_api import *


class mt_military_retirement_montana_source_wage_income(Variable):
    value_type = float
    entity = TaxUnit
    label = "Montana source wage income for the working military retiree exemption"
    unit = USD
    definition_period = YEAR
    documentation = (
        "Form WMRE Part II line 6, the return's Montana source wage income, "
        "which limits a working retiree's exemption. MCA 15-30-2120(8)(b) "
        "counts wages for services performed in Montana and net income from "
        "a trade, business, profession, occupation or farm carried on in "
        "Montana. PolicyEngine has no input for where work is done, so the "
        "formula counts all of the head's and spouse's wages and business, "
        "partnership, S corporation and farm income: the statute's amount "
        "when all of that work and activity is in Montana. For a return with "
        "work done or a business or farm carried on outside Montana, enter "
        "the Montana amount here. ARM 42.15.1501(2) leaves income from a "
        "passive activity (26 U.S.C. 469(c)) out. PolicyEngine does not "
        "record material participation, so the formula counts all of the "
        "return's Schedule C, partnership, S corporation and Schedule F "
        "income."
    )
    reference = (
        "https://archive.legmt.gov/bills/mca/title_0150/chapter_0300/part_0210/section_0200/0150-0300-0210-0200.html",
        "https://www.law.cornell.edu/regulations/montana/Mont-Admin-r-42.15.1501",
        # PDF pages 1, 3
        "https://revenue.mt.gov/files/Forms/Montana-Working-Military-Retirement-and-Survivor-Benefit-Exemption.pdf#page=1",
    )
    defined_for = StateCode.MT

    def formula(tax_unit, period, parameters):
        p = parameters(period).gov.states.mt.tax.income.subtractions.military_retirement
        person = tax_unit.members
        filer = person("is_tax_unit_head_or_spouse", period)
        # Form WMRE lines 2 to 5 count wages and the net income of a
        # business, a partnership or S corporation, and a farm, each at
        # least zero; line 6 adds them.
        total = 0
        for source in p.earned_income_sources:
            total = total + max_(0, tax_unit.sum(filer * person(source, period)))
        return total
