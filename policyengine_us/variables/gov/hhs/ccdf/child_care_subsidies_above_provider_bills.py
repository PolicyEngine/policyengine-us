from policyengine_us.model_api import *
from policyengine_us.tools.social_security_inputs import holds_dataset_inputs


class child_care_subsidies_above_provider_bills(Variable):
    value_type = float
    entity = SPMUnit
    definition_period = YEAR
    label = "Child care subsidies above each provider's bill"
    documentation = (
        "The part of child care subsidies that exceeds the child care bill of "
        "the provider it goes to. It pays none of another provider's bill. The "
        "model compares payments with bills in two states. In Vermont it does "
        "so by provider, when the household enters each child's charge or "
        "reports free care for a child. In Florida it compares the School "
        "Readiness payment with the bill for the eligible children, when the "
        "household enters a bill. Every other payment counts against the whole "
        "unit's bill and adds nothing here."
    )
    unit = USD

    def formula(spm_unit, period, parameters):
        # A dataset records what parents reported paying, not what each provider
        # billed.
        if holds_dataset_inputs(spm_unit.simulation):
            return np.zeros(spm_unit.count)
        above = add(
            spm_unit,
            period,
            ["vt_ccfap_payment_above_bill", "fl_sr_payment_above_bill"],
        )
        paid = add(spm_unit, period, ["vt_ccfap_child_payment", "fl_sr"])
        # A reform or an input can set the subsidy apart from the modeled
        # payments. Whatever it pays covers the providers' bills first.
        subsidies = spm_unit("child_care_subsidies", period)
        return np.clip(subsidies - (paid - above), 0, above)
