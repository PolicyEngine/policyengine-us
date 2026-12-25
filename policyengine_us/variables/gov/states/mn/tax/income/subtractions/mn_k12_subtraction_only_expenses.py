from policyengine_us.model_api import *


class mn_k12_subtraction_only_expenses(Variable):
    value_type = float
    entity = TaxUnit
    label = "Minnesota K-12 expenses that only the subtraction covers"
    documentation = (
        "The part of the tax unit's k12_tuition_and_fees that qualifies for "
        "the Minnesota K-12 Education Subtraction but not for the K-12 "
        "Education Credit, such as school tuition. The total still includes "
        "it. If left out, the credit counts the whole total."
    )
    unit = USD
    definition_period = YEAR
    # Subd. 4(a)(2): tuition and fees "that are not included in
    # education-related expenses".
    reference = "https://www.revisor.mn.gov/statutes/cite/290.0132#stat.290.0132.4"
    uprating = "gov.bls.cpi.cpi_u_less_food_and_energy"
