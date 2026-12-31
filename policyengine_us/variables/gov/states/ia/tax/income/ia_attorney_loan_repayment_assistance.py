from policyengine_us.model_api import *


class ia_attorney_loan_repayment_assistance(Variable):
    value_type = float
    entity = Person
    label = "Iowa attorney loan repayment assistance"
    unit = USD
    definition_period = YEAR
    defined_for = StateCode.IA
    documentation = (
        "Loan repayment assistance received under the Iowa attorney loan "
        "repayment program (Iowa Code 256.232), whether paid to this person "
        "or to the lender, to the extent included in federal adjusted gross "
        "income. Enter the same amount in the federal income it is reported "
        "as, since this input does not add to federal income."
    )
    # Acts PDF page 11 (ch. 1192, sec. 22); Code PDF page 13 (Iowa Code 422.7(48))
    reference = (
        "https://www.legis.iowa.gov/docs/acts/2026/CH1192.pdf#page=11",
        "https://www.legis.iowa.gov/docs/code/2027/422.7.pdf#page=13",
    )
