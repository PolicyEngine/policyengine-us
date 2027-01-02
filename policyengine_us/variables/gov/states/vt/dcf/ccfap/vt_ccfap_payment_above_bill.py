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
        "exceeds the bill for regular care. From 2026 each marked UPK program "
        "combines its children's payments and itemized charges. With one unit "
        "bill, a program combines payments only if it includes a preschooler, "
        "a child in reported free care and everyone allocated a positive "
        "share of the bill. Otherwise only reported free care creates an "
        "excess on a unit bill. With itemized charges, an omitted charge "
        "counts as zero."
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
        payment = add(person, period, ["vt_ccfap_child_payment"])
        bill = max_(add(person, period, ["vt_ccfap_child_bill"]), 0)
        reported = reports_childcare_charge(person, period)
        age_group = person("vt_ccfap_age_group", period.first_month)
        preschool = age_group == age_group.possible_values.PRESCHOOL
        second = person("vt_ccfap_shares_second_upk_program", period)
        first = person("vt_ccfap_shares_upk_program", period) & ~second
        balance = payment - bill
        excess = max_(balance, 0)
        result = (itemizes | reported) * excess
        for program in (first, second):
            # One bill identifies a program's tuition only if nobody outside
            # that program carries any of it.
            one_bill = (
                unit.any(program & reported)
                & unit.any(program & preschool)
                & unit.any(program & (bill > 0))
                & ~unit.any(~program & (bill > 0))
            )
            shared = program & (itemizes | one_bill)
            # Scale only positive balances so each child can still use the
            # remaining excess for their own after-school bill.
            program_excess = max_(unit.sum(shared * balance), 0)
            separate_excess = unit.sum(shared * excess)
            fraction = program_excess / where(separate_excess > 0, separate_excess, 1)
            result = where(shared, excess * fraction, result)
        return result


def payment_less_bill(person, period, itemizes):
    payment = add(person, period, ["vt_ccfap_child_payment"])
    bill = max_(add(person, period, ["vt_ccfap_child_bill"]), 0)
    knows_bill = itemizes | reports_childcare_charge(person, period)
    return knows_bill * (payment - bill)
