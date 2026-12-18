from policyengine_us.model_api import (
    USD,
    YEAR,
    Person,
    StateCode,
    Variable,
    max_,
    where,
)


class pa_taxable_income_indiv(Variable):
    value_type = float
    entity = Person
    label = "Pennsylvania taxable income attributable to each filer"
    unit = USD
    documentation = (
        "The part of PA-40 line 9 attributable to the head or spouse. "
        "A sole filer reports the entire amount. With two filers, only "
        "amounts recorded by person can be assigned to each spouse."
    )
    definition_period = YEAR
    reference = (
        # PA-40 IN, pages 20-21: each spouse's deductions are limited to
        # the income that spouse would report separately.
        "https://www.pa.gov/content/dam/copapwp-pagov/en/revenue/documents/formsandpublications/formsforindividuals/pit/documents/2025/2025_pa-40in.pdf#page=20",
        # Medicaid waiver payments are always taxable as PA compensation.
        "https://www.pa.gov/agencies/revenue/forms-and-publications/pa-personal-income-tax-guide/gross-compensation#IncomeItemsTaxablePA",
    )
    defined_for = StateCode.PA

    def formula(person, period, parameters):
        filer = person("is_tax_unit_head_or_spouse", period)
        own = person("pa_income_before_tax_unit_exclusions", period)
        # The tax-unit exclusion for Treasury interest is the sum of
        # individual amounts, so we know which spouse received it.
        sources = parameters(period).gov.states.pa.tax.income.nontaxable_income_sources
        if "us_govt_interest" in sources:
            own = own - person("us_govt_interest_person", period)
        # With just one filer, even amounts entered on line 9 directly
        # belong to that filer. Never split a tax-unit amount between spouses.
        sole_filer = person.tax_unit.sum(filer) == 1
        line_9 = person.tax_unit("pa_total_taxable_income", period)
        return where(sole_filer, line_9, max_(0, own)) * filer
