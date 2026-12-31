from policyengine_us.model_api import *


class student_loan_interest_for_others(Variable):
    value_type = float
    entity = Person
    label = "Student loan interest for somebody else's education"
    documentation = (
        "The part of this person's student_loan_interest that was paid on "
        "loans for somebody else's education, such as a child's, or for a "
        "for-profit college. Minnesota's student loan credit leaves it out. "
        "Zero means that all of the interest was for the person's own "
        "education at a public or nonprofit college."
    )
    unit = USD
    definition_period = YEAR
    reference = "https://www.revisor.mn.gov/statutes/cite/290.0682#stat.290.0682.1"
