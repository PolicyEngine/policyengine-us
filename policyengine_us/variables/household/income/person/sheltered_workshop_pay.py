from policyengine_us.model_api import *


class sheltered_workshop_pay(Variable):
    value_type = float
    entity = Person
    label = "Qualifying sheltered workshop pay"
    unit = USD
    definition_period = YEAR
    default_value = 0
    documentation = (
        "Wages already included in employment income for services at a sheltered "
        "workshop. Include only pay earned solely from activities that are part "
        "of medical care when receiving that care is the main reason for being "
        "at the workshop. Enter the pay after pre-tax payroll deductions such "
        "as a health premium. Include income tax and Social Security tax "
        "withheld from the pay. A sheltered workshop is a school that offers "
        "special instruction or training to alleviate the person's disability "
        "and is run by a tax-exempt section 501(c)(3) organization or a "
        "government (IRC 152(d)(4)(B)). The pay counts for this exclusion only "
        "if the person is permanently and totally disabled. If the filer pays "
        "half or less of the person's support, enter care_and_support_costs and "
        "care_and_support_payments_from_tax_filer. Without these amounts, the "
        "model assumes the support test is met."
    )
    reference = "https://www.law.cornell.edu/uscode/text/26/152#d_4"
