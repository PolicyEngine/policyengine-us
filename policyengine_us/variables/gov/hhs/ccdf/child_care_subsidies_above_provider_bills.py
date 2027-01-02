from policyengine_us.model_api import *
from policyengine_us.tools.social_security_inputs import holds_dataset_inputs

# The payments compared with the providers' bills, and their parts above a bill.
COMPARED_PAYMENTS = [
    "vt_ccfap_child_payment",
    "fl_sr",
    "de_poc",
    "dc_ccsp",
    "oh_ccap",
]
PAYMENTS_ABOVE_BILLS = [
    "vt_ccfap_payment_above_bill",
    "fl_sr_payment_above_bill",
    "de_poc_payment_above_bill",
    "dc_ccsp_payment_above_bill",
    "oh_ccap_payment_above_bill",
]


class child_care_subsidies_above_provider_bills(Variable):
    value_type = float
    entity = SPMUnit
    definition_period = YEAR
    label = "Child care subsidies above each provider's bill"
    documentation = (
        "The part of child care subsidies that exceeds the child care bill of "
        "the provider it goes to. It pays none of another provider's bill. The "
        "model compares payments with bills in four states, and in D.C. for "
        "families with a confirmed free place. In Vermont it does "
        "so by provider, when the household enters each child's charge or "
        "reports free care for a child. From 2026 each of two marked UPK "
        "programs combines its own payments and charges after UPK. A single "
        "unit bill qualifies if one marked program includes a preschooler, a "
        "child in reported free care and everyone sharing the bill. Otherwise "
        "only the free child's payment counts here for a unit bill. "
        "Florida compares regular charges by child, by provider type with an "
        "itemized unit bill, or in total with an incomplete unit bill. Without "
        "any regular bill the whole School Readiness payment is above the "
        "bill. Delaware compares each authorized child's rate with their "
        "charge and pools shares of unassigned bills before deducting the "
        "family fee. Ohio compares each eligible child's PFCC rate with their "
        "reported charge and accounts for the family copay. Other payments "
        "add nothing here."
    )
    unit = USD

    def formula(spm_unit, period, parameters):
        # A dataset records what parents reported paying, not what each provider
        # billed.
        if holds_dataset_inputs(spm_unit.simulation):
            return np.zeros(spm_unit.count)
        above = add(spm_unit, period, PAYMENTS_ABOVE_BILLS)
        paid = add(spm_unit, period, COMPARED_PAYMENTS)
        # A reform or an input can set the subsidy apart from the modeled
        # payments. Whatever it pays covers the providers' bills first.
        subsidies = spm_unit("child_care_subsidies", period)
        return np.clip(subsidies - (paid - above), 0, above)
