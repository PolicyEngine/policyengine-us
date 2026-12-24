from policyengine_us.model_api import *


class rental_income(Variable):
    value_type = float
    entity = Person
    label = "rental income"
    documentation = (
        "Income from rental of property. For income tax, leave out rent from a "
        "home the person uses as a residence and rents for fewer than 15 days "
        "in the year, which gross income excludes (IRC 280A(g)). Benefit "
        "programs also read this amount and may count that rent."
    )
    unit = USD
    definition_period = YEAR
    reference = "https://www.law.cornell.edu/uscode/text/26/280A#g"
    uprating = "calibration.gov.irs.soi.rental_income"
