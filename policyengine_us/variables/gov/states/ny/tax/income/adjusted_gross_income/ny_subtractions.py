from policyengine_us.model_api import *


class ny_subtractions(Variable):
    value_type = float
    entity = TaxUnit
    label = "New York AGI subtractions"
    unit = USD
    documentation = "Subtractions from NY AGI over federal AGI."
    definition_period = YEAR
    reference = (
        # N.Y. Comp. Codes R. & Regs. tit. 20 § 112.3
        "https://www.law.cornell.edu/regulations/new-york/20-NYCRR-112.3",
        # N.Y. Tax Law § 612(a), (c)(3), (c)(3-a), (c)(3-c), (c)(7)
        "https://newyork.public.law/laws/n.y._tax_law_section_612",
        # 2025 Form IT-201-I, who must file (dependents)
        "https://www.tax.ny.gov/pdf/2025/inc/it201i_2025.pdf#page=3",
        # 2025 Form IT-201-I, lines 26 and 29
        "https://www.tax.ny.gov/pdf/2025/inc/it201i_2025.pdf#page=9",
    )
    defined_for = StateCode.NY

    def formula(tax_unit, period, parameters):
        p = parameters(period).gov.states.ny.tax.income.agi.subtractions
        # Each subtraction applies only to amounts included in federal AGI.
        # Dependents' income is not in the filer's federal AGI; they report
        # it on their own return, so only the head's and spouse's count.
        other_sources = [s for s in p.sources if s != "taxable_public_pension_income"]
        total_subtractions = (
            tax_unit_non_dep_add(tax_unit, period, other_sources)
            if other_sources
            else np.zeros(tax_unit.count, dtype=np.float32)
        )
        if "taxable_public_pension_income" in p.sources:
            # N.Y. Tax Law § 612(c)(3) subtracts public pensions only to the
            # extent includible in federal AGI (taxable_pension_income).
            person = tax_unit.members
            non_dependent = ~person("is_tax_unit_dependent", period)
            public_pension = person(
                "taxable_in_state_and_federal_public_pension_income", period
            )
            total_pension = person("taxable_pension_income", period)
            public_subtraction = min_(max_(public_pension, 0), max_(total_pension, 0))
            total_subtractions = total_subtractions + tax_unit.sum(
                public_subtraction * non_dependent
            )
        # Prevent negative subtractions from acting as additions
        return max_(0, total_subtractions)
