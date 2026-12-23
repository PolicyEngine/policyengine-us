from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.vt.dcf.ccfap.vt_ccfap_child_bill import (
    itemizes_childcare_charges,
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
        "exceeds the child's bill for child care and after-school care. The "
        "model has no input for which children share a provider, so it treats "
        "each child as having a separate one. It is zero unless the household "
        "enters a positive charge for someone in the SPM unit, since one bill "
        "for the unit doesn't say what each provider charged. Once the "
        "household enters one, a child without a charge counts as billed "
        "nothing."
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
        after_school = person("after_school_expenses", period)
        itemizes = itemizes_childcare_charges(person.spm_unit, period)
        return itemizes * max_(payment - bill - after_school, 0)
