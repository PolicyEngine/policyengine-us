from policyengine_us.model_api import *


class pfic_deferred_tax_interest(Variable):
    value_type = float
    entity = Person
    definition_period = YEAR
    unit = USD
    label = "Interest on deferred PFIC tax"
    documentation = (
        "Enter the interest from Form 8621, line 16f (IRC 1291(c)(3)), "
        "reported on Schedule 2, line 17p. Enter the tax in pfic_deferred_tax. "
        "Include the current-year share of the distribution as ordinary "
        "income in miscellaneous_income."
    )
    reference = (
        "https://www.law.cornell.edu/uscode/text/26/1291#c_3",
        "https://www.irs.gov/pub/irs-pdf/f8621.pdf#page=3",
        "https://www.irs.gov/pub/irs-prior/f1040s2--2025.pdf#page=2",
    )
