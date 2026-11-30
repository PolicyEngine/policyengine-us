from policyengine_us.model_api import *


class mt_qualifying_military_pay_share(Variable):
    value_type = float
    entity = Person
    label = "Share of military pay qualifying for Montana's active-duty subtraction"
    definition_period = YEAR
    default_value = 0
    defined_for = StateCode.MT
    reference = "https://mca.legmt.gov/bills/mca/title_0150/chapter_0300/part_0210/section_0200/0150-0300-0210-0200.html"
    documentation = (
        "Fraction from 0 to 1 of military_service_income that qualifies under "
        "MCA 15-30-2120(3)(c)(i)-(ii) and is included in federal taxable income. "
        "For Montana residents, count regular armed forces active-duty pay if "
        "they entered active duty from Montana, and National Guard pay under "
        "Title 10 orders or qualifying Title 32 homeland defense or contingency "
        "orders. Include the qualifying pay in employment_income. Reserve "
        "mt_other_subtractions for amounts reported as other subtractions."
    )
