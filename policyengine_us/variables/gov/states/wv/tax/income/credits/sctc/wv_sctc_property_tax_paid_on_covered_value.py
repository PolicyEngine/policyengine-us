from policyengine_us.model_api import *


class wv_sctc_property_tax_paid_on_covered_value(Variable):
    value_type = float
    entity = TaxUnit
    label = "West Virginia homestead property tax paid on the SCTC-covered assessment"
    unit = USD
    definition_period = YEAR
    reference = (
        "https://code.wvlegislature.gov/11-21-21/",
        "https://tax.wv.gov/Documents/PIT/2025/it140.PersonalIncomeTaxFormsAndInstructions.2025.pdf#page=36",
    )
    # Enter the amount from SCTC-A, Part III, line 2. It reflects any early
    # payment discount and excludes late-payment penalties and interest.
