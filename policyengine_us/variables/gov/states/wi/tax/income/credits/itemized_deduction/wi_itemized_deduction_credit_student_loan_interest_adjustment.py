from policyengine_us.model_api import *


class wi_itemized_deduction_credit_student_loan_interest_adjustment(Variable):
    value_type = float
    entity = TaxUnit
    label = "Change in the student loan interest deduction for Wisconsin's itemized deduction credit"
    unit = USD
    documentation = (
        "How much the Schedule I differences change the student loan "
        "interest deduction in federal adjusted gross income as computed for "
        "Wisconsin."
    )
    definition_period = YEAR
    defined_for = StateCode.WI
    reference = (
        "https://www.law.cornell.edu/uscode/text/26/221",
        # Example 2: a Schedule I difference changes the deduction.
        "https://www.revenue.wi.gov/WisconsinTaxBulletin/193.pdf#page=11",
    )

    def formula(tax_unit, period, parameters):
        # With the federal deduction repealed, there is nothing to change.
        if not above_the_line(parameters, period, ["student_loan_interest_ald"]):
            return 0
        p = parameters(period).gov.irs.ald.student_loan_interest
        person = tax_unit.members
        filing_status = tax_unit("filing_status", period)
        joint = filing_status == filing_status.possible_values.JOINT
        eligible = person("student_loan_interest_ald_eligible", period)
        interest = tax_unit.sum(eligible * person("student_loan_interest", period))
        capped_interest = min_(interest, p.cap[filing_status])
        # student_loan_interest_ald uses both spouses' income on a joint
        # return and otherwise the eligible filer's own.
        person_magi = person("student_loan_interest_ald_magi", period)
        magi = where(
            joint, tax_unit.sum(person_magi), tax_unit.sum(eligible * person_magi)
        )
        start = p.reduction.start[filing_status]
        divisor = p.reduction.divisor[filing_status]

        def deduction(income):
            # student_loan_interest_ald, with this modified AGI.
            excess = max_(0, income - start)
            rate = np.divide(
                excess,
                divisor,
                out=np.zeros_like(excess, dtype=float),
                where=divisor != 0,
            )
            return max_(capped_interest * (1 - rate), 0)

        adjustment = add(
            tax_unit,
            period,
            [
                "wi_itemized_deduction_credit_income_adjustment",
                "wi_itemized_deduction_credit_social_security_adjustment",
            ],
        )
        return deduction(magi + adjustment) - deduction(magi)
