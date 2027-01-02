from policyengine_us.model_api import *


class own_student_loan_payments(Variable):
    value_type = float
    entity = Person
    label = "Student loan payments for own higher education"
    documentation = (
        "Principal and interest paid this year on loans for your own higher "
        "education, less tax-free employer repayments. Exclude payments on "
        "a child's loan. Minnesota's student loan credit needs at least one "
        "loan for an undergraduate or graduate degree program at a public or "
        "nonprofit school that is eligible for Minnesota student aid or, "
        "outside Minnesota, takes part in the federal Pell Grant program. "
        "Without such a loan enter zero for Minnesota. With one, count "
        "payments on all your own qualified loans."
    )
    unit = USD
    definition_period = YEAR
    reference = "https://www.revisor.mn.gov/statutes/cite/290.0682#stat.290.0682.1"
