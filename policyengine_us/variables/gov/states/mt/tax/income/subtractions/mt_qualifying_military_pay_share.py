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
        "Supply the fraction from 0 to 1 of military_service_income that qualifies "
        "under MCA 15-30-2117(2) for 2019 through 2023 or MCA 15-30-2120(3)(c)"
        "(i)-(ii) from 2024 and is included in federal income. The caller must "
        "classify the pay before setting this input. "
        "Count regular active-duty pay only for Montana residents who entered "
        "active duty from Montana. If all pay is regular active-duty pay and the "
        "servicemember entered from another state, supply a share of 0. "
        "Count Montana residents' National Guard pay under Title 10 orders or "
        "under Title 32 homeland defense or contingency orders while serving "
        "in a unit engaged in that activity. Exclude annual training, inactive "
        "duty training and active Guard and Reserve duty. Include qualifying "
        "pay in employment_income as well as military_service_income because "
        "the subtraction is limited to the person's taxable wages. Without a "
        "share, no pay is subtracted. Reserve mt_other_subtractions for amounts reported "
        "as other subtractions."
    )
