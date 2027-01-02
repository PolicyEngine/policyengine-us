from policyengine_us.model_api import *


class cdcc_qualified_care_expenses(Variable):
    value_type = float
    entity = TaxUnit
    label = "Qualified care expenses before dependent care benefits"
    unit = USD
    definition_period = YEAR
    reference = (
        "https://uscode.house.gov/us/usc/t26/s21/#b-2",
        "https://uscode.house.gov/us/usc/t26/s129/#e-1",
        "https://www.irs.gov/pub/irs-prior/f2441--2017.pdf#page=2",
        "https://www.irs.gov/pub/irs-prior/f2441--2025.pdf#page=2",
    )

    def formula(tax_unit, period, parameters):
        # A qualifying child cannot make an absent adult's care qualify.
        # Keep pooled adult costs when another adult could qualify.
        person = tax_unit.members
        adult = ~person("is_child", period) & person(
            "is_incapable_of_self_care", period
        )
        eligible = person("is_cdcc_eligible", period)
        candidate = person("is_tax_unit_dependent", period) | (
            person("is_tax_unit_head_or_spouse", period)
            & person.tax_unit("tax_unit_married", period)
        )
        excluded = tax_unit.any(adult & candidate & ~eligible) & ~tax_unit.any(
            adult & eligible
        )
        expenses = tax_unit("cdcc_qualifying_childcare_expenses", period) + where(
            excluded, 0, tax_unit.sum(person("care_expenses", period))
        )
        has_qualifying_individual = tax_unit("count_cdcc_eligible", period) > 0
        return where(has_qualifying_individual, max_(expenses, 0), 0)
