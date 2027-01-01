from policyengine_us.model_api import *


class mt_rebate_unmarried_filer(Variable):
    value_type = bool
    entity = TaxUnit
    label = "Explicitly unmarried filer for Montana's 2021 income tax rebate"
    definition_period = YEAR
    defined_for = StateCode.MT
    documentation = (
        "The two adults on the return were listed in separate one-person "
        "marital units before marital inference, without a supplied marriage "
        "or joint filing. Used only for the MCA 15-30-2191(1)(b) rebate cap."
    )
    reference = "https://web.archive.org/web/20250210203531/https://archive.legmt.gov/bills/mca/title_0150/chapter_0300/part_0210/section_0910/0150-0300-0210-0910.html"
