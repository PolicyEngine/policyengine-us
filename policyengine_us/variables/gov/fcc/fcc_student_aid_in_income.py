from policyengine_us.model_api import *


class fcc_student_aid_in_income(Variable):
    value_type = float
    entity = Person
    definition_period = YEAR
    unit = USD
    label = "Student financial aid included in Lifeline income"
    documentation = (
        "For 2012 through 2015, enter student financial aid "
        "already counted in this person's income. Report each dollar only once. "
        "Blank or zero leaves the amount unidentified and subtracts nothing."
    )
    reference = (
        "https://www.govinfo.gov/content/pkg/FR-2012-03-02/pdf/2012-4978.pdf",
        "https://www.govinfo.gov/content/pkg/CFR-2015-title47-vol3/pdf/CFR-2015-title47-vol3-sec54-400.pdf",
    )
