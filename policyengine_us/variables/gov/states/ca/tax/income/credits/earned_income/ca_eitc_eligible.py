from policyengine_us.model_api import *
from policyengine_us.tools.section_911 import elects_section_911_exclusion
from policyengine_us.tools.state_eitc_helpers import (
    eitc_filing_status_eligible,
    leaves_living_apart_blank,
)
from policyengine_us.tools.tin_inputs import has_taxpayer_number


class ca_eitc_eligible(Variable):
    value_type = bool
    entity = TaxUnit
    label = "CalEITC eligible"
    unit = USD
    definition_period = YEAR
    defined_for = StateCode.CA
    reference = (
        "https://leginfo.legislature.ca.gov/faces/codes_displaySection.xhtml?lawCode=RTC&sectionNum=17052.",
        "https://www.ftb.ca.gov/forms/2024/2024-3514-booklet.html",
        "https://www.ftb.ca.gov/forms/2025/2025-3514-booklet.pdf#page=6",
        "https://www.law.cornell.edu/uscode/text/26/32#c_1_A_ii",
        "https://www.ftb.ca.gov/forms/2023/2023-3514-booklet.pdf#page=4",
        "https://www.ftb.ca.gov/forms/2019/2019-3514-instructions.html",
        "https://www.ftb.ca.gov/forms/2026/2026-3514-booklet.html",
    )

    def formula(tax_unit, period, parameters):
        person = tax_unit.members
        p = parameters(period).gov.states.ca.tax.income.credits.earned_income

        age = person("age", period)
        is_dependent = person("is_tax_unit_dependent", period)

        meets_age_requirements = tax_unit.any(
            (age >= p.eligibility.age.min)
            & (age <= p.eligibility.age.max)
            & ~is_dependent
        )

        eitc_investment_income = tax_unit("eitc_relevant_investment_income", period)

        meets_investment_income_requirements = (
            eitc_investment_income <= p.eligibility.max_investment_income
        )

        # FTB 3514 Step 1 requires federal AGI below the exclusive income limit.
        # Compare supplied income without optional whole-dollar return rounding.
        federal_agi = tax_unit("adjusted_gross_income", period)
        meets_agi_requirements = federal_agi < p.phase_out.final.end

        # California adopts IRC 32(c)(1)(A)(ii)(III) in RTC 17052: without a qualifying
        # child, neither joint filer may be another taxpayer's dependent.
        # FTB sends joint filers past the dependency question (3514, Step 4(d)).
        # Apply the dependency restriction rather than the instructions' shortcut.
        has_qualifying_child = tax_unit.any(
            person("ca_is_qualifying_child_for_caleitc", period)
        )
        # The would-be claimant's filing exception (not required to file and
        # filing only for a refund, Publication 596) restores the credit.
        dependent_elsewhere = tax_unit(
            "head_or_spouse_is_dependent_elsewhere_without_filing_exception", period
        )
        meets_dependency_requirements = has_qualifying_child | ~dependent_elsewhere

        # R&TC 17052(a) follows IRC 32, so through 2019 the filer and any
        # spouse need a social security number valid for the EITC (2019 FTB
        # 3514 instructions, Step 1). From 2020, R&TC 17052(p) also accepts an
        # individual taxpayer identification number, so each of them needs one
        # or the other.
        if p.eligibility.itin_eligible:
            is_head_or_spouse = person("is_tax_unit_head_or_spouse", period)
            meets_identification_requirements = tax_unit.all(
                ~is_head_or_spouse | has_taxpayer_number(person, period)
            )
        else:
            meets_identification_requirements = tax_unit(
                "filer_meets_eitc_identification_requirements", period
            )

        # FTB 3514 Step 4(d) applies to a separate California RDP return. A parent
        # who doesn't say whether the partners lived apart keeps the credit that the
        # federal status allows.
        status = tax_unit("ca_filing_status", period)
        same_status = status == tax_unit("filing_status", period)
        california_eligible = same_status | eitc_filing_status_eligible(
            tax_unit,
            period,
            parameters,
            filing_status=status,
            living_apart_blank=leaves_living_apart_blank(tax_unit, period),
        )

        return (
            meets_age_requirements
            & meets_investment_income_requirements
            & meets_agi_requirements
            & meets_dependency_requirements
            & meets_identification_requirements
            # FTB 3514 Step 1 and IRC 32(c)(1)(C) bar Form 2555 claimants.
            & ~elects_section_911_exclusion(tax_unit, period)
            & tax_unit("eitc_marital_eligible", period)
            & california_eligible
        )
