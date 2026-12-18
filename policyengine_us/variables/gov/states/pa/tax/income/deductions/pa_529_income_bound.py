from policyengine_us.model_api import USD, YEAR, Person, StateCode, Variable, max_


class pa_529_income_bound(Variable):
    value_type = float
    entity = Person
    label = "Upper bound on each filer's Pennsylvania income for the 529 deduction"
    unit = USD
    definition_period = YEAR
    reference = "https://www.pa.gov/content/dam/copapwp-pagov/en/revenue/documents/formsandpublications/formsforindividuals/pit/documents/2025/2025_pa-40in.pdf#page=21"
    defined_for = StateCode.PA

    def formula(person, period, parameters):
        filer = person("is_tax_unit_head_or_spouse", period)
        own = person("pa_taxable_income_indiv", period)
        line_9 = person.tax_unit("pa_total_taxable_income", period)
        unassigned = line_9 - person.tax_unit.sum(own * filer)
        # All positive unassigned income could belong to either spouse.
        # A negative remainder can only lower a spouse's separate income.
        return max_(0, own + max_(0, unassigned)) * filer
