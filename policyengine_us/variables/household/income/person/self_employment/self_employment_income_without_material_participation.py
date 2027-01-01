from policyengine_us.model_api import *


class self_employment_income_without_material_participation(Variable):
    value_type = float
    entity = Person
    label = "Self-employment income without material participation"
    unit = USD
    documentation = (
        "The part of self_employment_income from Schedule C businesses in "
        "which the taxpayer does not materially participate under section "
        "469(h). A spouse's participation counts. Enter profit as positive "
        "and loss as negative, before the deductions for self-employment "
        "tax, retirement plans and health insurance. This amount is already "
        "included in self_employment_income. It defaults to zero, so all "
        "that income counts as active for the section 199A(i) minimum "
        "unless an amount is entered."
    )
    definition_period = YEAR
    default_value = 0
    uprating = "calibration.gov.irs.soi.self_employment_income_per_capita"
    reference = (
        "https://www.law.cornell.edu/uscode/text/26/199A#i_2_B",
        "https://www.law.cornell.edu/uscode/text/26/469#h",
        "https://www.law.cornell.edu/cfr/text/26/1.469-5T",
        "https://www.irs.gov/pub/irs-pdf/f1040sc.pdf#page=1",  # Line G
    )
