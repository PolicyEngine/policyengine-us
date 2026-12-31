from policyengine_us.model_api import *


class own_student_loan_payments(Variable):
    value_type = float
    entity = Person
    label = "Student loan payments for own higher education"
    documentation = (
        "Principal and interest paid this year on loans for your own degree "
        "program at a public or nonprofit college, less tax-free employer "
        "repayments. Exclude payments on loans for a for-profit college and "
        "on a child's loan."
    )
    unit = USD
    definition_period = YEAR
    reference = "https://www.revisor.mn.gov/statutes/cite/290.0682#stat.290.0682.1"
