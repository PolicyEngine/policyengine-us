from policyengine_us.model_api import USD, YEAR, Person, StateCode, Variable, add


class pa_income_before_tax_unit_exclusions(Variable):
    value_type = float
    entity = Person
    label = "Pennsylvania income before exclusions recorded at the tax unit"
    unit = USD
    definition_period = YEAR
    reference = (
        "https://www.pa.gov/content/dam/copapwp-pagov/en/revenue/documents/formsandpublications/formsforindividuals/pit/documents/2025/2025_pa-40in.pdf#page=8",
        # Medicaid waiver payments are always taxable as PA compensation.
        "https://www.pa.gov/agencies/revenue/forms-and-publications/pa-personal-income-tax-guide/gross-compensation#IncomeItemsTaxablePA",
    )
    defined_for = StateCode.PA

    def formula(person, period, parameters):
        # Shared by the separate line 9 calculation and the pre-deduction
        # split for Schedule SP, which omits tax-unit sources entirely.
        sources = parameters(period).gov.states.pa.tax.income.nontaxable_income_sources
        person_sources = [
            source
            for source in sources
            if person.entity.get_variable(source, check_existence=True).entity.is_person
        ]
        nontaxable = add(person, period, person_sources)
        gross_income = person("irs_gross_income", period)
        taxable_deferrals = person("pa_taxable_elective_deferrals", period)
        waiver_pay = person("excluded_medicaid_waiver_payments", period)
        return gross_income + taxable_deferrals + waiver_pay - nontaxable
