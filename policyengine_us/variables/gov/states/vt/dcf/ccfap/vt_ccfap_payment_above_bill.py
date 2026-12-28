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
        "exceeds the bill for regular care. From 2026, itemized charges and "
        "payments are combined for children marked vt_ccfap_shares_upk_program "
        "in the same SPM unit. Other children keep separate balances. When the "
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
        itemizes = itemizes_childcare_charges(person.spm_unit, period)
        return max_(payment_less_bill(person, period, itemizes), 0)

    def formula_2026(person, period, parameters):
        unit = person.spm_unit
        itemizes = itemizes_childcare_charges(unit, period)
        balance = payment_less_bill(person, period, itemizes)
        excess = max_(balance, 0)
        shared = person("vt_ccfap_shares_upk_program", period) & itemizes
        # Page 2 pools tuition at one program. Scale down only the children's
        # positive balances so each can still cover its own after-school bill.
        program_excess = max_(unit.sum(shared * balance), 0)
        separate_excess = unit.sum(shared * excess)
        fraction = program_excess / where(separate_excess > 0, separate_excess, 1)
        return where(shared, excess * fraction, excess)


def payment_less_bill(person, period, itemizes):
    payment = add(person, period, ["vt_ccfap_child_payment"])
    bill = max_(add(person, period, ["vt_ccfap_child_bill"]), 0)
    knows_bill = itemizes | reports_childcare_charge(person, period)
    return knows_bill * (payment - bill)
