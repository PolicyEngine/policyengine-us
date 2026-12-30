from policyengine_us.model_api import *


class itemized_only_educator_expense(Variable):
    value_type = float
    entity = Person
    label = "Educator expenses that qualify only for the itemized deduction"
    unit = USD
    documentation = (
        "Unreimbursed expenses that qualify for the itemized educator expense "
        "deduction from 2026 but not for the above-the-line deduction: "
        "supplementary materials and other listed items used as part of "
        "instructional activity outside the classroom, nonathletic supplies "
        "for health or physical education courses, and the qualified expenses "
        "of an interscholastic sports administrator or coach who works in a "
        "school for at least 900 hours in the school year and is not "
        "otherwise an eligible educator. Do not repeat amounts entered in "
        "educator_expense, whose above-cap part is itemized automatically. "
        "No effect before 2026. Defaults to zero."
    )
    definition_period = YEAR
    reference = (
        "https://www.law.cornell.edu/uscode/text/26/67#g",
        # Public Law 119-21, section 70110
        "https://www.govinfo.gov/content/pkg/PLAW-119publ21/pdf/PLAW-119publ21.pdf#page=94",
        # Publication 529 (December 2026), itemized educator expenses
        "https://www.irs.gov/pub/irs-pdf/p529.pdf#page=4",
    )
