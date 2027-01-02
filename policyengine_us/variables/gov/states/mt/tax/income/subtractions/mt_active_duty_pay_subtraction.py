from policyengine_us.model_api import *


class mt_active_duty_pay_subtraction(Variable):
    value_type = float
    entity = Person
    label = "Montana qualifying active-duty military pay subtraction"
    unit = USD
    definition_period = YEAR
    defined_for = StateCode.MT
    reference = (
        "https://mca.legmt.gov/bills/2019/mca/title_0150/chapter_0300/part_0210/section_0170/0150-0300-0210-0170.html",
        "https://mca.legmt.gov/bills/mca/title_0150/chapter_0300/part_0210/section_0200/0150-0300-0210-0200.html",
        "https://revenuefiles.mt.gov/files/Forms/Montana-Individual-Income-Tax-Return-Form-2-Instructions/2024_Montana_Individual_Income_Tax_Return_Form_2_Instructions.pdf#page=26",
        "https://revenuefiles.mt.gov/files/Forms/Montana-Individual-Income-Tax-Return-Form-2-Instructions/2025_Montana_Individual_Income_Tax_Return_Form_2_Instructions.pdf#page=24",
    )

    def formula_2019(person, period, parameters):
        military_pay = person("military_service_income", period)
        qualifying_share = person("mt_qualifying_military_pay_share", period)
        qualifying_pay = max_(military_pay, 0) * clip(qualifying_share, 0, 1)
        return min_(qualifying_pay, person("irs_employment_income", period))
