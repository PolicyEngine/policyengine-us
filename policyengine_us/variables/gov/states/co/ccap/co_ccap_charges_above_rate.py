from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.ccdf.child_care_charges_providers_absorb import (
    subsidy_in_effect,
)


def eligible_charges_above_rate(spm_unit, period, parameters, charges):
    """The part of the eligible children's monthly charges above the county
    rate, while the program is in effect."""
    # The bar comes with the provider's CCCAP fiscal agreement, so it
    # lasts only while the program pays. A child whose parent fee covers
    # the whole reimbursement gets no payment but is still in CCCAP, so
    # the test reads the program, not the payment.
    if not all(
        subsidy_in_effect(spm_unit, name, period, parameters)
        for name in ("co_ccap_subsidy", "co_child_care_subsidies")
    ):
        return spm_unit.filled_array(0)
    # The county pays each eligible child's charges up to the county rate
    # (co_ccap_reimbursement), and the provider absorbs the rest. CDEC
    # lets a provider charge the family for care the county hasn't
    # authorized, but no input separates that care, so the model reads
    # every reported charge as authorized care.
    person = spm_unit.members
    eligible_child = person("co_ccap_child_eligible", period)
    county_rate = person("co_ccap_maximum_monthly_payment", period)
    return spm_unit.sum(max_(charges - county_rate, 0) * eligible_child)


class co_ccap_charges_above_rate(Variable):
    value_type = float
    entity = SPMUnit
    unit = USD
    definition_period = MONTH
    label = "Colorado Child Care Assistance Program charges above the county rate"
    documentation = (
        "The eligible children's charges above the county reimbursement rate, "
        "which the provider may not collect from the family. A reform that "
        "repeals co_ccap_subsidy or co_child_care_subsidies leaves no fiscal "
        "agreement to bar them, so the family pays them."
    )
    defined_for = "co_ccap_eligible"
    reference = (
        # 8 CCR 1403-1 3.128(T), PDF page 116: a provider may not charge a
        # CCCAP family more than the daily reimbursement rate in its fiscal
        # agreement.
        "https://www.sos.state.co.us/CCR/GenerateRulePdf.do?ruleVersionId=12658&fileName=8%20CCR%201403-1#page=116",
    )

    def formula(spm_unit, period, parameters):
        charges = spm_unit.members("co_ccap_child_charges", period)
        return eligible_charges_above_rate(spm_unit, period, parameters, charges)
