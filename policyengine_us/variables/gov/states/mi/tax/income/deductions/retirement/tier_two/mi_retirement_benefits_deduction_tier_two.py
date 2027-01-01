from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.mi.tax.income.deductions.retirement.mi_pension_benefit import (
    missing_pension,
)


class mi_retirement_benefits_deduction_tier_two(Variable):
    value_type = float
    entity = TaxUnit
    label = "Michigan tier two retirement and pension benefits deduction"
    unit = USD
    definition_period = YEAR
    reference = "https://www.legislature.mi.gov/Laws/MCL?objectName=mcl-206-30"  # (9)(b) and (c)
    defined_for = StateCode.MI

    def formula(tax_unit, period, parameters):
        p = parameters(period).gov.states.mi.tax.income.deductions
        tier_two = p.standard.tier_two
        birth_year = tax_unit("older_spouse_birth_year", period)
        eligible = tier_two.birth_year.calc(birth_year) & (
            period.start.year - birth_year < tier_two.age_threshold
        )

        person = tax_unit.members
        filer = person("is_tax_unit_head_or_spouse", period)
        # MCL 206.30(9)(c) imposes no retirement date for this birth cohort.
        uncovered = person("retirement_benefits_from_ss_exempt_employment", period) > 0
        filing_status = tax_unit("filing_status", period)
        base = tier_two.amount.base[filing_status]
        cap = base + tier_two.amount.increase * tax_unit.sum(filer & uncovered)
        military = person("mi_military_retirement_subtraction", period) > 0
        tier_one = tax_unit("mi_retirement_benefits_deduction_tier_one_amount", period)
        cap = where(tax_unit.any(filer & military), min_(cap, tier_one), cap)
        cap = max_(0, cap - missing_pension(tax_unit, period))

        # MCL 206.30(8)(a)(ii) limits individual account distributions.
        ira = parameters(period).gov.irs.income.exemption.traditional_distribution
        ira_eligible = (person("age", period) >= ira.age_threshold) | person(
            "is_disabled", period
        )
        sources = p.retirement_benefits.sources
        ira_sources = [
            source
            for source in sources
            if source
            in {
                "taxable_ira_distributions",
                "taxable_sep_distributions",
                "taxable_roth_conversions",
            }
        ]
        other_sources = [source for source in sources if source not in ira_sources]
        benefits = add(person, period, other_sources) + ira_eligible * add(
            person, period, ira_sources
        )
        return where(eligible, min_(cap, tax_unit.sum(filer * benefits)), 0)
