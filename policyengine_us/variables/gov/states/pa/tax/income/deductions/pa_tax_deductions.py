from policyengine_us.model_api import *


class pa_tax_deductions_person(Variable):
    value_type = float
    entity = Person
    label = "Identifiable Pennsylvania deductions before the income limit"
    unit = USD
    definition_period = YEAR
    defined_for = StateCode.PA
    reference = "https://www.pa.gov/content/dam/copapwp-pagov/en/revenue/documents/formsandpublications/formsforindividuals/pit/documents/2025/2025_pa-40o.pdf#page=1"

    def formula(person, period, parameters):
        tuition = person("pa_529_plan_deduction_person", period)
        if has_input_for_period(person.simulation, "pa_other_subtractions", period):
            return tuition
        return tuition + add(
            person, period, ["pa_hsa_deduction_person", "pa_able_deduction_person"]
        )


class pa_tax_deductions(Variable):
    value_type = float
    entity = TaxUnit
    label = "PA deductions against taxable income"
    unit = USD
    definition_period = YEAR
    reference = (
        "https://www.pa.gov/content/dam/copapwp-pagov/en/revenue/documents/formsandpublications/formsforindividuals/pit/documents/2021/2021_pa-40in.pdf#page=20",
        "https://www.pa.gov/content/dam/copapwp-pagov/en/revenue/documents/formsandpublications/formsforindividuals/pit/documents/2025/2025_pa-40in.pdf#page=21",
    )
    defined_for = StateCode.PA

    def formula(tax_unit, period, parameters):
        deductions = add(
            tax_unit, period, ["pa_529_plan_deduction", "pa_other_subtractions"]
        )
        total_taxable_income = tax_unit("pa_total_taxable_income", period)
        if not deductions.any():
            return deductions
        separate = tax_unit("pa_separate_incomes_available", period)
        status = tax_unit("filing_status", period)
        joint = status == status.possible_values.JOINT
        if not joint.any():
            return min_(deductions, total_taxable_income)
        person = tax_unit.members
        filer = ~person("is_tax_unit_dependent", period)
        payments = person("pa_tax_deductions_person", period)
        income = person("pa_separate_taxable_income", period)
        # Schedule O limits each spouse to their own line 9. When income
        # is partly pooled, either spouse could own all of the remainder.
        combined = tax_unit.sum(income.astype(np.float64) * filer)
        interest = tax_unit("pa_unattributed_us_govt_interest", period)
        minimum = combined - interest
        consistent = (total_taxable_income >= minimum) | np.isclose(
            minimum, total_taxable_income, rtol=1e-6, atol=0.005
        )
        additions = tax_unit("pa_other_additions", period)
        remainder = np.round(
            max_(0, max_(additions, total_taxable_income - combined)), 2
        )
        limit = income + tax_unit.project(where(separate, 0, remainder))
        excess = tax_unit.sum(max_(0, payments - limit) * filer)
        allowed = deductions - where(separate | (joint & consistent), excess, 0)
        return min_(allowed, total_taxable_income)
