from policyengine_us.model_api import *


class ms_ccpp_short_term_disability_payments(Variable):
    value_type = float
    entity = Person
    definition_period = MONTH
    unit = USD
    label = "Mississippi CCPP short-term disability payments"
    documentation = (
        "Gross short-term disability payments received in the month, "
        "excluding amounts already included in another CCPP countable income "
        "source. Report the short-term portion separately from the general "
        "disability_benefits input."
    )
    defined_for = StateCode.MS
    reference = "https://www.sos.ms.gov/adminsearch/ACCode/00000340c.pdf#page=29"

    # Preserve exact cents through both monthly and annual input proration.
    dtype = np.float64
