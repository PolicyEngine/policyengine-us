from policyengine_us.model_api import *


class medicaid_child_home_care_premium_income(Variable):
    entity = Person
    value_type = float
    unit = USD
    definition_period = YEAR
    label = "Annual family income used for child home care Medicaid premiums"
    documentation = (
        "This is separate from the child's own eligibility income. Arkansas "
        "defaults to family tax returns' combined adjusted gross income, less "
        "dependent child allowances and excess Schedule A medical and dental "
        "expenses. Idaho defaults to family gross income. Enter the agency's "
        "annual budget on the child when returns, allowable costs, custodial "
        "relationships or the reference period differ."
    )
    reference = (
        "https://humanservices.arkansas.gov/divisions-shared-services/medical-services/healthcare-programs/tefra/tefra-premiums-how-much-will-i-pay/",
        "https://adminrules.idaho.gov/rules/current/16/160305.pdf#page=59",
    )

    def formula_2026(person, period, parameters):
        state = person.household("state_code_str", period)
        income = person.filled_array(0.0)
        if (state == "ID").any():
            gross = person.family.sum(person("irs_gross_income", period))
            income = where(state == "ID", gross, income)
        if (state == "AR").any():
            p = parameters(
                period
            ).gov.hhs.medicaid.eligibility.categories.child_home_care
            head = person("is_tax_unit_head", period)
            agi = person.tax_unit("adjusted_gross_income", period)
            medical = person.tax_unit("medical_expense_deduction", period)
            child = person("age", period) < p.age_limit
            dependents = person.family.sum(
                child & person("is_tax_unit_dependent", period)
            )
            # Count each return once, including a joint return.
            after_expenses = person.family.sum(where(head, agi - medical, 0))
            adjusted = after_expenses - dependents * p.AR.dependent_deduction
            income = where(state == "AR", adjusted, income)
        return max_(income, 0)
