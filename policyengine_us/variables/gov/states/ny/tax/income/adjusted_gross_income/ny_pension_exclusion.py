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
        # Own and deceased spouse's pensions share one $20,000 limit
        "https://www.tax.ny.gov/pit/file/information_for_seniors.htm",
    )

    def formula(person, period, parameters):
        # Fetching values from separate YAML files
        p = parameters(
            period
        ).gov.states.ny.tax.income.agi.subtractions.pension_exclusion

        other_sources = [s for s in p.sources if s != "taxable_private_pension_income"]
        pension_income = (
            add(person, period, other_sources)
            if other_sources
            else np.zeros(person.count, dtype=np.float32)
        )
        if "taxable_private_pension_income" in p.sources:
            # N.Y. Tax Law § 612(c)(3-a) excludes only pensions includible in
            # federal AGI. Reading the federal aggregate taxable_pension_income
            # less only the line 26 pension keeps other states’ pensions on
            # line 29. This calculation handles both
            # component inputs (where taxable_pension_income sums public +
            # private) and aggregate inputs without ever subtracting pension
            # income that Core zero-filled out of federal AGI.
            total_pension = person("taxable_pension_income", period)
            public_pension = max_(
                person("taxable_in_state_and_federal_public_pension_income", period), 0
            )
            pension_income = pension_income + max_(total_pension - public_pension, 0)
        # A beneficiary gets the exclusion that the decedent would have had,
        # "regardless of the age of the beneficiary" (20 NYCRR
        # 112.3(c)(2)(iv)). So the decedent's age counts for an inherited
        # pension, and the person's own age for all other income.
        pension_income = pension_income.astype(np.float64)
        inherited_income = min_(
            person("ny_inherited_pension_income", period), max_(pension_income, 0)
        )
        age = person("age", period)
        of_age = age >= p.min_age
        # When only some people in a simulation enter deceased_spouse_age,
        # everybody else's reads as zero. They keep their own age.
        entered_age = person("deceased_spouse_age", period)
        decedent_age = where(entered_age > 0, entered_age, age)
        # The entry is the age at the end of the year. A decedent who would be
        # 59 then qualifies at most for the payments of the last half-year.
        years = np.floor(decedent_age)
        decedent_of_age = where(decedent_age == age, of_age, years >= p.min_age)
        in_age_year = ~decedent_of_age & (years + 1 > p.min_age)
        entered_share = person("ny_pension_exclusion_beneficiary_share", period)
        no_share = entered_share < 0
        share = where(no_share, decedent_of_age, entered_share)
        # Above the limit, that half-year can fill the exclusion. Until a share
        # is entered, the person's own age decides there.
        by_own_age = no_share & in_age_year & (pension_income > p.cap)
        inherited_income = where(by_own_age, 0, inherited_income)
        exclusion = of_age * (pension_income - inherited_income) + min_(
            inherited_income, share * p.cap
        )
        # The exclusion applies only to pensions included in federal AGI.
        # Dependents' pensions are not; they report them on their own return.
        non_dependent = ~person("is_tax_unit_dependent", period)

        return non_dependent * min_(exclusion, p.cap)
