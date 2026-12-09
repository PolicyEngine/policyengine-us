from policyengine_us.model_api import *


class nyc_pass_through_entity_tax_direct_share(Variable):
    value_type = float
    entity = Person
    label = "New York City pass-through entity tax direct share"
    unit = USD
    documentation = (
        "The person's direct share of the New York City pass-through entity tax "
        "(Tax Law Article 24-B) paid by electing city partnerships and city "
        "resident S corporations, summed across entities, as reported on Form "
        "IT-653 Schedule A column D. Enter the person's partnership and S "
        "corporation income net of the pass-through entity tax the entity "
        "deducted federally. Entering income before that deduction would count "
        "the tax twice, because New York adds this credit back to federal "
        "adjusted gross income (Form IT-225 code A-222)."
    )
    definition_period = YEAR
    reference = (
        "https://www.nysenate.gov/legislation/laws/TAX/1310",
        "https://www.nysenate.gov/legislation/laws/TAX/870",
        "https://www.tax.ny.gov/pdf/2025/inc/it653_2025_fill_in.pdf",
    )
    defined_for = StateCode.NY
