from policyengine_us.model_api import *


class unemployment_insurance_filing_day(Variable):
    value_type = int
    entity = Person
    label = "Day the unemployment insurance claim was filed"
    definition_period = YEAR
    documentation = (
        "Actual filing date in Oregon or Maine, counting January 1 as day 1. "
        "Zero keeps the annual Oregon rate or Maine's filing-window estimate. "
        "In Maine also enter the benefit-year start day. For an earlier "
        "filing count backwards from January 1 using negative days."
    )
    reference = (
        "https://www.legislature.maine.gov/statutes/26/title26sec1191.html",
        "https://www.oregon.gov/employ/NewsAndMedia/Documents/2026-05-29-Minimum-Maximum-Weekly-Benefit-Amounts.pdf",
    )

    def calculate_output(simulation, variable_name, period):
        # The filing date belongs to just this claim.
        return simulation.calculate(variable_name, period)
