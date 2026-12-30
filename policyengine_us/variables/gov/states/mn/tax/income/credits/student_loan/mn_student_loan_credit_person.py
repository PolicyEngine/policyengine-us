from policyengine_us.model_api import *


class mn_student_loan_credit_person(Variable):
    value_type = float
    entity = Person
    label = "Minnesota student loan credit per filer"
    unit = USD
    definition_period = YEAR
    reference = (
        "https://www.revisor.mn.gov/statutes/2018/cite/290.0682",
        "https://www.revisor.mn.gov/laws/2021/1/14/#laws.1.12.0",
        "https://www.revisor.mn.gov/statutes/cite/290.0682",
    )
    defined_for = StateCode.MN

    def formula_2017(person, period, parameters):
        earned = person("earned_income", period)
        deduction = person("self_employment_tax_ald_person", period)
        filer = person("is_tax_unit_head_or_spouse", period)
        agi = person.tax_unit("adjusted_gross_income", period)
        return _credit(
            person, period, parameters, filer * max_(0, earned - deduction), agi
        )

    def formula_2021(person, period, parameters):
        # Candidate: us-mn:student-loan-earned-income
        # Subd. 1(c) includes taxable pensions and Social Security via the
        # marriage credit definition, despite Schedule M1SLC line 6.
        earned = person("mn_marriage_credit_earned_income", period)
        filer = person("is_tax_unit_head_or_spouse", period)
        income = filer * max_(0, earned)
        tax_unit = person.tax_unit
        total = tax_unit.sum(income)
        share = np.divide(income, total, out=np.zeros_like(income), where=total > 0)
        status = tax_unit("filing_status", period)
        joint = status == status.possible_values.JOINT
        agi = tax_unit("adjusted_gross_income", period)
        return _credit(
            person, period, parameters, income, where(joint, share * agi, agi)
        )


def _credit(person, period, parameters, income, agi):
    p = parameters(period).gov.states.mn.tax.income.credits.student_loan
    payments = max_(0, person("own_student_loan_payments", period))
    # Subd. 1(g): only loans for the person's own education count.
    own_interest = person("student_loan_interest", period) - person(
        "student_loan_interest_for_others", period
    )
    interest = min_(payments, max_(0, own_interest))
    borrowed = person("own_student_loan_amount_borrowed", period)
    # Even when the original balance is unknown, it covers principal repaid.
    principal = max_(borrowed, payments - interest)
    loan_limit = interest + p.loan_rate * principal
    reduction = p.income_rate * max_(0, agi - p.income_threshold)
    payment_limit = max_(0, payments - reduction)
    return min_(min_(payment_limit, income), min_(loan_limit, p.maximum))
