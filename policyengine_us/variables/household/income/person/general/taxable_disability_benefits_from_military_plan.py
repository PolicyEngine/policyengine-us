from policyengine_us.model_api import *


class taxable_disability_benefits_from_military_plan(Variable):
    value_type = float
    entity = Person
    label = "taxable military disability retired pay in disability benefits"
    unit = USD
    documentation = (
        "The part of disability_benefits_from_military_plan that is taxable for "
        "certain. State exclusions for military retired pay use it. "
        "tax_exempt_disability_benefits doesn't say which plan the exempt part "
        "comes from, so the model takes all of it off the military amount. That "
        "is exact for a person whose exempt benefits all come from the military "
        "plan. For a person with exempt benefits from another plan it can be too "
        "low, and state tax too high."
    )
    definition_period = YEAR
    reference = (
        "https://uscode.house.gov/us/usc/t26/s104/#a-4",
        "https://www.irs.gov/pub/irs-prior/p525--2024.pdf#page=19",
    )

    def formula(person, period, parameters):
        # The federal income source list starts in 2010, so earlier years
        # keep the result without disability pay.
        if period.start.year < 2010:
            return 0
        # A reform can take the benefits off the federal list. Then no state
        # starts from income that holds them.
        sources = parameters(period).gov.irs.gross_income.sources
        if "taxable_disability_benefits" not in sources:
            return 0
        military = person("disability_benefits_from_military_plan", period)
        tax_exempt = max_(0, person("tax_exempt_disability_benefits", period))
        # A military amount that isn't in disability_benefits isn't in gross
        # income either, so the taxable total is the limit.
        taxable = person("taxable_disability_benefits", period)
        return max_(0, min_(military - tax_exempt, taxable))
