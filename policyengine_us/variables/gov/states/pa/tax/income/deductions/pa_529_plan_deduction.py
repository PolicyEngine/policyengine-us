from policyengine_us.model_api import (
    USD,
    YEAR,
    StateCode,
    TaxUnit,
    Variable,
    min_,
    where,
)


class pa_529_plan_deduction(Variable):
    value_type = float
    entity = TaxUnit
    label = "Pennsylvania deduction for contributions to 529 plans"
    unit = USD
    definition_period = YEAR
    reference = (
        "https://revenue-pa.custhelp.com/app/answers/detail/a_id/2208/~/what-is-the-limit-on-a-deduction-to-a-529-plan",
        "https://www.pa529.com/faqs/",
        # PA-40 IN, pages 20-21
        "https://www.pa.gov/content/dam/copapwp-pagov/en/revenue/documents/formsandpublications/formsforindividuals/pit/documents/2025/2025_pa-40in.pdf#page=20",
    )
    defined_for = StateCode.PA

    def formula(tax_unit, period, parameters):
        p = parameters(period).gov.states.pa.tax.income.deductions.plan_529
        person = tax_unit.members
        filer = person("is_tax_unit_head_or_spouse", period)
        pooled_cap = p.cap * tax_unit.sum(person("pa_529_beneficiary_count", period))
        by_person = tax_unit("pa_529_contributions_by_person", period)
        separate = tax_unit.sum(filer * person("pa_529_plan_deduction_indiv", period))
        # Even when the contributions cannot be assigned, they cannot
        # exceed the sum of the filers' separate deduction ceilings.
        contributions = tax_unit("investment_in_529_plan", period)
        ceilings = tax_unit.sum(filer * person("pa_529_deduction_ceiling", period))
        pooled = min_(contributions, ceilings)
        return min_(pooled_cap, where(by_person, separate, pooled))
