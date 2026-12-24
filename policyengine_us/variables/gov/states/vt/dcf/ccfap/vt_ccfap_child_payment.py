from policyengine_us.model_api import *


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
        rate = person("vt_ccfap_child_rate", period)
        share = person("vt_ccfap_assigned_family_share", period)
        return person.spm_unit("vt_ccfap_eligible", period) * (rate - share)
