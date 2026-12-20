from policyengine_us.model_api import *


class ny_pension_exclusion(Variable):
    value_type = float
    entity = Person
    label = "New York pension exclusion"
    unit = USD
    definition_period = YEAR
    defined_for = StateCode.NY
    reference = (
        # N.Y. Comp. Codes R. & Regs. tit. 20 § 112.3
        "https://www.law.cornell.edu/regulations/new-york/20-NYCRR-112.3",
        # N.Y. Tax Law § 612(c)(3-a)
        "https://newyork.public.law/laws/n.y._tax_law_section_612",
        # 2025 Form IT-201-I, line 29 and "Married taxpayers"
        "https://www.tax.ny.gov/pdf/2025/inc/it201i_2025.pdf#page=9",
        "https://www.tax.ny.gov/pdf/2025/inc/it201i_2025.pdf#page=10",
    )

    def formula(person, period, parameters):
        # Fetching values from separate YAML files
        p = parameters(
            period
        ).gov.states.ny.tax.income.agi.subtractions.pension_exclusion

        pension_income = add(person, period, p.sources)
        if "taxable_private_pension_income" in p.sources:
            # A direct aggregate taxable_pension_income input leaves the public
            # and private components at zero (and zero-fills other household
            # members). Add any unclassified pension income without counting
            # separately exempt public pensions or double-counting classified
            # private pensions.
            public_pension = person("taxable_public_pension_income", period)
            private_pension = person("taxable_private_pension_income", period)
            total_pension = person("taxable_pension_income", period)
            unclassified_pension = max_(
                total_pension - (public_pension + private_pension), 0
            )
            pension_income = pension_income + unclassified_pension
        age = person("age", period)
        meets_age_test = age >= p.min_age
        # The exclusion applies only to pensions included in federal AGI.
        # Dependents' pensions are not; they report them on their own return.
        head_or_spouse = person("is_tax_unit_head_or_spouse", period)

        return head_or_spouse * meets_age_test * min_(pension_income, p.cap)
