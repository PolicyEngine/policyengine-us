from policyengine_us.model_api import *


class ia_gross_income(Variable):
    value_type = float
    entity = Person
    label = "Iowa gross income"
    unit = USD
    definition_period = YEAR
    reference = (
        "https://revenue.iowa.gov/sites/default/files/2022-01/IA1040%2841-001%29.pdf",
        "https://revenue.iowa.gov/media/2650/download?inline",
        "https://revenue.iowa.gov/sites/default/files/2023-01/2022IA1040%2841001%29.pdf",
        "https://revenue.iowa.gov/media/2721/download?inline",
    )
    defined_for = StateCode.IA

    def formula(person, period, parameters):
        sources = parameters(period).gov.states.ia.tax.income.gross_income.sources
        gross = add(person, period, sources)
        if period.start.year not in (2021, 2022):
            return gross

        # IA 1040 line 6 follows federal Schedule D. The signed sources
        # already deduct each loss, so restore only the disallowed part.
        tax_unit = person.tax_unit
        filer = ~person("is_tax_unit_dependent", period)
        losses = person("capital_losses", period)
        allowed = tax_unit("capital_losses_allowed_against_gains", period) + tax_unit(
            "limited_capital_loss", period
        )
        disallowed = max_(0, tax_unit.sum(filer * losses) - allowed)
        # A separately entered federal loss need not appear in Iowa's sum.
        signed_losses = max_(0, -person("capital_gains", period))
        matched = ~tax_unit.any(filer & (losses != signed_losses))
        capital_addition = filer_share(person, period, losses) * disallowed * matched

        # Line 14, item M takes the current Form 461 excess, excluding the
        # NOL adjustment. Identify the owner from business items in Iowa's sum.
        business_income = add(
            person,
            period,
            [
                "self_employment_income",
                "sstb_self_employment_income",
                "farm_operations_income",
                "rental_income",
                "estate_income",
                "partnership_s_corp_income",
            ],
        )
        owner = filer & (business_income < 0)
        excess = tax_unit("excess_business_loss", period)
        # A combined line 14 entry may already include the excess. Losses
        # outside Iowa's sources or multiple owners also leave it ambiguous.
        ambiguous = (person("ia_other_additions", period) > 0) | (
            person("farm_rent_income", period) < 0
        )
        identifiable = (
            (tax_unit.sum(owner) == 1)
            & ~tax_unit.any(filer & ambiguous)
            & (tax_unit("other_net_gain", period) >= 0)
        )
        business_addition = where(
            identifiable & owner & (excess <= -business_income), excess, 0
        )
        return gross + capital_addition + business_addition
