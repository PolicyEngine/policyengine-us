from policyengine_us.model_api import *


class la_retirement_exemption_person(Variable):
    value_type = float
    entity = Person
    label = "Louisiana retirement exemption for each person"
    unit = USD
    definition_period = YEAR
    reference = (
        "https://www.legis.la.gov/legis/Law.aspx?d=102133",
        "https://dam.ldr.la.gov/taxforms/IT540i-WEB-2025-Revised-7-26.pdf#page=7",
    )
    defined_for = StateCode.LA

    def formula(person, period, parameters):
        # R.S. 47:44.1(A) and the IT-540 Code 06E worksheet cap the exemption
        # on retirement income remaining after the separate Schedule E exclusions.
        # Only Louisiana and federal public pensions are separately exempt.
        public_pension = person("taxable_public_pension_income", period)
        private_pension = person("taxable_private_pension_income", period)
        total_pension = person("taxable_pension_income", period)
        # A direct aggregate input can leave the total at zero for other household
        # members. Keep their classified private pensions and add any unclassified income.
        unclassified_pension = max_(
            total_pension - (public_pension + private_pension), 0
        )
        other_retirement_income = add(
            person,
            period,
            [
                "taxable_retirement_distributions",
                "taxable_roth_conversions",
            ],
        )
        retirement_income = (
            private_pension
            + person("other_state_public_pension_income", period)
            + unclassified_pension
            + other_retirement_income
        )
        age = person("age", period)
        p = parameters(period).gov.states.la.tax.income.exempt_income.retirement
        cap = p.cap.calc(age)
        deductible_retirement = min_(retirement_income, cap)
        is_head_or_spouse = person("is_tax_unit_head_or_spouse", period)
        return deductible_retirement * is_head_or_spouse
