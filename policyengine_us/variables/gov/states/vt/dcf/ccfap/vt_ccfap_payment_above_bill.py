from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.vt.dcf.ccfap.vt_ccfap_child_bill import (
    itemizes_childcare_charges,
    reports_childcare_charge,
)


class vt_ccfap_payment_above_bill(Variable):
    value_type = float
    entity = Person
    unit = USD
    definition_period = YEAR
    defined_for = StateCode.VT
    label = "Vermont CCFAP payment above the bill for the child's care"
    documentation = (
        "The part of the state's yearly payment to the child's provider that "
        "exceeds the child's bill for child care. An after-school bill is "
        "separate from it. The model has no input for which children share a "
        "provider, so it treats each child as having a separate one. When the "
        "household enters one bill for the SPM unit, only a child in reported "
        "free care has a payment above the bill, since one bill doesn't say what "
        "each other provider charged. Once the household enters a positive "
        "charge for someone, a child without a charge counts as billed nothing."
    )
    reference = (
        # PDF page 1 has each invoice take off that program's CCFAP payment.
        # Pages 2 and 7 let a program collect more from the state than its
        # tuition. Page 2 pools siblings' tuition only at one program, when one
        # of them is in prekindergarten.
        "https://outside.vermont.gov/dept/DCF/Policies%20Procedures%20Guidance/CDD-Memo-UPK-and-CCFAP-family-tuition-Summer-2026-Update.pdf#page=1",
        "https://outside.vermont.gov/dept/DCF/Policies%20Procedures%20Guidance/CDD-Memo-UPK-and-CCFAP-family-tuition-Summer-2026-Update.pdf#page=2",
        "https://outside.vermont.gov/dept/DCF/Policies%20Procedures%20Guidance/CDD-Memo-UPK-and-CCFAP-family-tuition-Summer-2026-Update.pdf#page=7",
    )

    def formula(person, period, parameters):
        payment = add(person, period, ["vt_ccfap_child_payment"])
        bill = max_(add(person, period, ["vt_ccfap_child_bill"]), 0)
        knows_bill = itemizes_childcare_charges(
            person.spm_unit, period
        ) | reports_childcare_charge(person, period)
        return knows_bill * max_(payment - bill, 0)
