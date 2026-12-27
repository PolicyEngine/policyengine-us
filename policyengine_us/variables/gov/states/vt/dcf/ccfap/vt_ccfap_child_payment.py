from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.vt.dcf.ccfap._income_schedule import (
    month_average,
)
from policyengine_us.variables.gov.states.vt.dcf.ccfap.vt_ccfap_child_rate import (
    rates_in_parts,
)


class vt_ccfap_child_payment(Variable):
    value_type = float
    entity = Person
    unit = USD
    definition_period = MONTH
    defined_for = "vt_ccfap_eligible_child"
    label = "Vermont CCFAP payment to the child's provider"
    reference = (
        # Question 1
        "https://outside.vermont.gov/dept/DCF/Shared%20Documents/CDD/CCFAP/CCFAP-Understanding-Payments.pdf#page=1",
        # Blended example 5
        "https://outside.vermont.gov/dept/DCF/Policies%20Procedures%20Guidance/CDD-Memo-UPK-and-CCFAP-family-tuition-Summer-2026-Update.pdf#page=9",
    )

    def formula(person, period, parameters):
        # The month's average payment, by the days of each part. Days on which the
        # family doesn't qualify add no rate and take no share.
        rates = rates_in_parts(person, period, parameters)
        rate = month_average(rates, period, parameters)
        share = person("vt_ccfap_assigned_family_share", period)
        # In the share's 32 bits, so that a share that fills the rate leaves nothing.
        payment = rate.astype(share.dtype) - share
        return person.spm_unit("vt_ccfap_eligible", period) * payment
