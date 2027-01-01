from policyengine_us.model_api import *


class ny_pass_through_entity_tax_direct_share(Variable):
    value_type = float
    entity = Person
    label = "New York State pass-through entity tax direct share"
    unit = USD
    documentation = (
        "The person's direct share of the New York State pass-through entity tax "
        "(Tax Law Article 24-A) paid by electing partnerships and S corporations, "
        "summed across entities, as reported on Form IT-653 Schedule A column C. "
        "Enter the person's partnership and S corporation income net of the "
        "pass-through entity tax the entity deducted federally. Entering income "
        "before that deduction would count the tax twice, because New York adds "
        "this credit back to federal adjusted gross income (Form IT-225 code A-219)."
    )
    definition_period = YEAR
    reference = (
        "https://www.nysenate.gov/legislation/laws/TAX/606",
        "https://www.nysenate.gov/legislation/laws/TAX/863",
        "https://www.tax.ny.gov/pdf/2025/inc/it653_2025_fill_in.pdf",
    )
    defined_for = StateCode.NY
