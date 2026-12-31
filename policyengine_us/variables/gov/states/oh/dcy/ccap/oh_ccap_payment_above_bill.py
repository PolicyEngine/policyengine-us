from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.vt.dcf.ccfap.vt_ccfap_child_bill import (
    reports_childcare_charge,
)


class oh_ccap_payment_above_bill(Variable):
    value_type = float
    entity = SPMUnit
    unit = USD
    definition_period = MONTH
    defined_for = StateCode.OH
    label = "Ohio publicly funded child care payment above provider bills"
    reference = (
        "https://codes.ohio.gov/ohio-administrative-code/rule-5180:6-1-10",
        "https://codes.ohio.gov/assets/laws/administrative-code/authenticated/5180/2/16/5180$2-16-05_20221211.pdf",
    )

    def formula(spm_unit, period, parameters):
        payment = spm_unit("oh_ccap", period)
        if not np.any(payment):
            return payment
        person = spm_unit.members
        rate = person("oh_ccap_rate_with_addons", period)
        charge = person("pre_subsidy_childcare_expenses", period)
        # A pooled bill cannot establish a particular provider's excess.
        itemized = reports_childcare_charge(person, period.this_year)
        # Under (M)(2) a provider may not ask the family for a charge above the
        # rate. The family bill still holds that part, so another provider's
        # excess covers it first.
        excess = max_(spm_unit.sum(where(itemized & (rate > 0), rate - charge, 0)), 0)
        # The family pays its copay toward the bills. Only the remaining
        # payment can be kept by providers above their charges.
        covered = spm_unit.sum(rate) - excess
        copay = spm_unit("oh_ccap_copay", period)
        return np.clip(payment - max_(covered - copay, 0), 0, excess)
