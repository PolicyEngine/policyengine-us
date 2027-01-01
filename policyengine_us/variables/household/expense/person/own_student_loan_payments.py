from policyengine_us.model_api import *


class own_student_loan_payments(Variable):
    value_type = float
    entity = Person
    label = "Student loan payments for own higher education"
    documentation = (
        "Principal and interest paid this year on loans for your own higher "
        "education, less tax-free employer repayments. Exclude payments on "
        "a child's loan. Minnesota's student loan credit counts only loans for "
        "an undergraduate or graduate degree program at a public or nonprofit "
        "school, so leave out payments on loans for a for-profit school there."
    )
    unit = USD
    definition_period = YEAR
    reference = "https://www.revisor.mn.gov/statutes/cite/290.0682#stat.290.0682.1"
