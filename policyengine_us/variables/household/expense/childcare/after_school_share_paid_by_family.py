from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.ccdf.child_care_charges_providers_absorb import (
    listed_amounts,
)
from policyengine_us.variables.household.expense.childcare.childcare_expenses import (
    AFTER_SCHOOL_SUBSIDIES,
)


class after_school_share_paid_by_family(Variable):
    value_type = float
    entity = SPMUnit
    definition_period = YEAR
    unit = "/1"
    label = "Share of after-school care bills that the family pays"
    documentation = (
        "The family's share excludes subsidies and charges providers must absorb."
    )

    def formula(spm_unit, period, parameters):
        person = spm_unit.members
        charge = max_(person("after_school_expenses", period), 0)
        bills = spm_unit.sum(charge)
        if not np.any(bills > 0):
            return np.ones(spm_unit.count)
        paid = listed_amounts(spm_unit, period, parameters, AFTER_SCHOOL_SUBSIDIES)
        absorbed = spm_unit("child_care_charges_providers_absorb", period) - spm_unit(
            "regular_child_care_charges_providers_absorb", period
        )
        excess = person("vt_ccfap_payment_above_bill", period)
        vermont = spm_unit.sum(min_(max_(excess, 0), charge))
        aid = max_(paid, 0) + max_(absorbed, 0) + vermont
        net = np.clip(bills - aid, 0, bills)
        return np.divide(net, bills, out=np.ones_like(bills), where=bills > 0)
