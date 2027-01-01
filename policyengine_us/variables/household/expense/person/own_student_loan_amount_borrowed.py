from policyengine_us.model_api import *


class own_student_loan_amount_borrowed(Variable):
    value_type = float
    entity = Person
    label = "Original student loan amount for own higher education"
    documentation = (
        "Total originally borrowed on qualified loans for your own higher "
        "education, before any principal repayments."
    )
    unit = USD
    definition_period = YEAR
    reference = "https://www.revisor.mn.gov/statutes/cite/290.0682#stat.290.0682.2"
