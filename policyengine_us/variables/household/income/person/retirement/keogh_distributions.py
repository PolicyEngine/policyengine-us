from policyengine_us.model_api import *


class keogh_distributions(Variable):
    value_type = float
    entity = Person
    label = "Keogh plan distributions"
    unit = USD
    documentation = (
        "Distributions from a Keogh plan that gross income includes. Leave out "
        "a distribution, or the part of one, rolled over to an IRA or another "
        "eligible retirement plan (IRC 402(c)(1))."
    )
    definition_period = YEAR
    reference = "https://www.law.cornell.edu/uscode/text/26/402#c_1"
    uprating = "calibration.gov.irs.soi.taxable_pension_income_per_capita"
