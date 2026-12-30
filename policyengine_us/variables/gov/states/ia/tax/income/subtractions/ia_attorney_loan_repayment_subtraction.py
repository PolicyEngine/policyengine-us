from policyengine_us.model_api import *


class ia_attorney_loan_repayment_subtraction(Variable):
    value_type = float
    entity = Person
    label = "Iowa attorney loan repayment assistance subtraction"
    unit = USD
    definition_period = YEAR
    defined_for = StateCode.IA
    # Schedule 1, line 19, code qq (PDF page 75) and line 11, code bb (page 67)
    reference = (
        "https://www.legis.iowa.gov/docs/acts/2026/CH1192.pdf#page=11",
        "https://www.legis.iowa.gov/docs/code/2027/422.7.pdf#page=13",
        "https://revenue.iowa.gov/media/4687/download?inline#page=75",
        "https://revenue.iowa.gov/media/4687/download?inline#page=67",
    )

    def formula(person, period, parameters):
        p = parameters(
            period
        ).gov.states.ia.tax.income.subtractions.attorney_loan_repayment
        assistance = person("ia_attorney_loan_repayment_assistance", period)
        # Iowa Code 422.7(48)(b): assistance that was also deducted as
        # student loan interest under IRC 221 is not subtracted. The inputs do
        # not show which interest the assistance paid, so the model treats the
        # person's federal student loan interest deduction as paid with the
        # assistance first.
        federally_deducted = min_(
            assistance, person("student_loan_interest_ald", period)
        )
        # Iowa Code 422.7(48)(c) allows the subtraction in no more than six
        # consecutive tax years. The model does not track prior years, so it
        # does not apply that limit.
        # Source conflict us-ia:attorney-loan-repayment-federal-deduction-order
        return min_(assistance - federally_deducted, p.cap)
