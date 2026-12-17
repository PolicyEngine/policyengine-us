from policyengine_us.model_api import *


class pa_taxable_income_filed_separately(Variable):
    value_type = float
    entity = Person
    label = "Pennsylvania taxable income each spouse would report separately"
    unit = USD
    documentation = (
        "The head's or spouse's own Pennsylvania taxable income, before "
        "deductions: federal gross income plus the elective deferrals and the "
        "excluded Medicaid waiver pay Pennsylvania taxes, less the "
        "person-level amounts Pennsylvania does not tax. It leaves out "
        "amounts recorded only for the tax unit, such as pa_other_additions."
    )
    definition_period = YEAR
    reference = (
        # 2025 PA-40 IN, Line 10: the income "that would be calculated had
        # the taxpayer or spouse filed separately"
        "https://www.pa.gov/content/dam/copapwp-pagov/en/revenue/documents/formsandpublications/formsforindividuals/pit/documents/2025/2025_pa-40in.pdf#page=21",
        # Medicaid waiver payments are always taxable as PA compensation.
        "https://www.pa.gov/agencies/revenue/forms-and-publications/pa-personal-income-tax-guide/gross-compensation#IncomeItemsTaxablePA",
    )
    defined_for = StateCode.PA

    def formula(person, period, parameters):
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
        filer = person("is_tax_unit_head_or_spouse", period)
        return (
            max_(0, gross_income + taxable_deferrals + waiver_pay - nontaxable) * filer
        )
