from policyengine_us.model_api import *


class ar_taxable_dependent_care_benefits(Variable):
    value_type = float
    entity = Person
    label = "Arkansas taxable dependent care benefits"
    documentation = (
        "Employer-provided dependent care benefits included in Arkansas gross "
        "income above the A.C.A. § 26-51-404(b)(12)(A) exclusion, which adopts "
        "IRC § 129 as in effect on January 1, 2005 ($5,000 cap; $2,500 married "
        "filing separately) rather than federal 2021 ARPA or 2026+ increases."
    )
    unit = USD
    definition_period = YEAR
    reference = (
        "https://law.justia.com/codes/arkansas/title-26/subtitle-5/chapter-51/subchapter-4/section-26-51-404/",
        "https://www.govinfo.gov/content/pkg/USCODE-2005-title26/pdf/USCODE-2005-title26-chap1-subchapB-partIII.pdf#page=70",
    )
    defined_for = StateCode.AR

    def formula(person, period, parameters):
        tax_unit = person.tax_unit
        benefits = person("dependent_care_employer_benefits", period)
        unit_benefits = tax_unit.sum(benefits)
        if not np.any(unit_benefits > 0):
            if has_input_for_period(
                person.simulation, "taxable_dependent_care_benefits", period
            ):
                return person("taxable_dependent_care_benefits", period)
            return np.zeros_like(benefits)
        p_cap = parameters(
            period
        ).gov.states.ar.tax.income.gross_income.dependent_care_exclusion_cap
        filing_status = tax_unit("filing_status", period)
        treated_as_unmarried = tax_unit("cdcc_treated_as_unmarried", period)
        dollar_cap = where(
            treated_as_unmarried,
            p_cap["SINGLE"],
            p_cap[filing_status],
        )
        earned_income_limit = tax_unit("min_head_spouse_earned", period)
        qualified_expenses = where(
            tax_unit("count_cdcc_eligible", period) > 0,
            tax_unit("dependent_care_assistance_qualified_expenses", period),
            0,
        )
        ar_exclusion = max_(
            min_(
                unit_benefits,
                min_(qualified_expenses, min_(dollar_cap, earned_income_limit)),
            ),
            0,
        )
        unit_taxable = max_(unit_benefits - ar_exclusion, 0)
        share = np.divide(
            benefits,
            unit_benefits,
            out=np.zeros_like(benefits),
            where=unit_benefits > 0,
        )
        return unit_taxable * share
