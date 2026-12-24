from policyengine_us.model_api import *


class wv_sctc_payment_facts_available(Variable):
    """Confirm wv_sctc_property_tax_paid_on_covered_value, including a zero.

    The amount must be SCTC-A, Part III, line 2 for the qualifying homestead: tax
    paid on the covered assessment, after discounts, without penalties or interest.
    """

    value_type = bool
    entity = TaxUnit
    definition_period = YEAR
    default_value = False
    label = "West Virginia SCTC payment facts are confirmed"
    reference = "https://code.wvlegislature.gov/11-21-21/"
    defined_for = StateCode.WV
