from policyengine_us.model_api import *


class irs_gross_income(Variable):
    value_type = float
    entity = Person
    label = "Gross income"
    unit = USD
    documentation = "Gross income, as defined in the Internal Revenue Code."
    definition_period = YEAR
    reference = (
        "https://www.law.cornell.edu/uscode/text/26/61",
        "https://www.law.cornell.edu/uscode/text/26/131",
        "https://www.irs.gov/pub/irs-drop/n-14-07.pdf",
    )

    def formula(person, period, parameters):
        sources = parameters(period).gov.irs.gross_income.sources
        total = 0
        not_dependent = ~person("is_tax_unit_dependent", period)
        for source in sources:
            # Add positive values only - losses are deducted later.
            total += not_dependent * max_(0, add(person, period, [source]))
        # Live-in Medicaid waiver pay stays in employment income but is
        # excluded as difficulty of care payments (IRS Notice 2014-7, IRC
        # 131; Schedule 1 line 8s).
        excluded = person("excluded_medicaid_waiver_payments", period)
        return total - not_dependent * excluded
