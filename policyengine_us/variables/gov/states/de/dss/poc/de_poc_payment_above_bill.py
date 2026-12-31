from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.de.dss.poc.de_poc import de_poc_amounts


class de_poc_payment_above_bill(Variable):
    value_type = float
    entity = SPMUnit
    unit = USD
    definition_period = MONTH
    defined_for = StateCode.DE
    label = "Delaware Purchase of Care payment above provider bills"
    reference = (
        "https://www.mychildde.org/purchase-of-care-billing-guidance-for-june-2024/",
        "https://mychildde.org/wp-content/uploads/4.15.26-ACF-118-CCDF-FFY-2025-2027-For-Delaware.pdf#page=58",
    )

    def formula(spm_unit, period, parameters):
        if not parameters(
            period
        ).gov.states.de.dss.poc.rates.pays_above_provider_charge:
            return np.zeros(spm_unit.count)
        payment = spm_unit("de_poc", period)
        if not np.any(payment):
            return payment
        _, covered = de_poc_amounts(spm_unit, period, parameters)
        copay = spm_unit("de_poc_copay", period)
        return max_(payment - max_(covered - copay, 0), 0)
