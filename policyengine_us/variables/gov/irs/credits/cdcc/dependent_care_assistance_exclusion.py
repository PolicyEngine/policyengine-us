from policyengine_us.model_api import *
from policyengine_us.variables.household.income.person.dependent_care_employer_benefits import (
    form_2441_part_iii_line_15,
)


class dependent_care_assistance_exclusion(Variable):
    value_type = float
    entity = TaxUnit
    label = "Dependent care assistance excluded from gross income"
    documentation = (
        "Amount of employer-provided dependent care benefits excludable from "
        "gross income under IRC section 129. This is the amount that reduces "
        "the section 21(c) CDCC dollar limit (Form 2441 Part III)."
    )
    unit = USD
    definition_period = YEAR
    reference = (
        # Exclusion and its two limits.
        "https://www.law.cornell.edu/uscode/text/26/129#a_2",  # Dollar cap.
        "https://www.law.cornell.edu/uscode/text/26/129#a_2_C",  # Marital status.
        "https://www.law.cornell.edu/uscode/text/26/129#b",  # Earned income limit.
        # ARPA section 9632 temporarily increased the cap for 2021.
        "https://www.govinfo.gov/content/pkg/PLAW-117publ2/pdf/PLAW-117publ2.pdf#page=158",
        # Form 2441 Part III lines 12-26 compute the excluded benefit.
        "https://www.irs.gov/pub/irs-prior/f2441--2017.pdf#page=2",
        "https://www.irs.gov/pub/irs-prior/f2441--2021.pdf#page=2",
        "https://www.irs.gov/pub/irs-prior/f2441--2025.pdf#page=2",
        "https://www.irs.gov/instructions/i2441",
    )

    def formula(tax_unit, period, parameters):
        # Form 2441 line 15: employer-provided dependent care benefits (line
        # 12, W-2 box 10 less any amount above the plan's exclusion), less
        # benefits forfeited or carried forward (line 14). Line 13 (grace-period
        # carryovers used) is not modeled. Part III is for benefits the filer,
        # or a spouse filing jointly, received. The helper counts every member
        # who is not a tax unit dependent; a tax unit dependent's benefits go
        # on their own return.
        benefits = tax_unit.sum(form_2441_part_iii_line_15(tax_unit.members, period))
        if not np.any(benefits > 0):
            return np.zeros_like(benefits)
        p = parameters(period).gov.irs.gross_income.dependent_care_assistance_programs
        # Section 129(a)(2)(A) dollar cap by filing status (Form 2441 line 21;
        # $5,000, $2,500 MFS; $10,500 / $5,250 for 2021 under section
        # 129(a)(2)(D); raised to $7,500 / $3,750 after 2025 by OBBBA).
        # Section 129(a)(2)(C) determines marital status under section
        # 21(e)(3) and (4), so a separate filer treated as unmarried under
        # 21(e)(4) takes the unmarried cap, not the MFS half.
        filing_status = tax_unit("filing_status", period)
        treated_as_unmarried = tax_unit("cdcc_treated_as_unmarried", period)
        dollar_cap = where(
            treated_as_unmarried,
            p.reduction_amount["SINGLE"],
            p.reduction_amount[filing_status],
        )
        # Section 129(b) earned-income limitation: the exclusion cannot exceed
        # the taxpayer's earned income, or, for a married taxpayer, the lesser
        # of the taxpayer's and spouse's earned income (Form 2441 lines 18-19).
        # min_head_spouse_earned returns the taxpayer's earnings when unmarried
        # and the lesser of the two when married filing jointly.
        earned_income_limit = tax_unit("min_head_spouse_earned", period)
        # Form 2441 line 16 is independent of the modeled net childcare bill:
        # state subsidies can depend on AGI, which includes taxable benefits.
        qualified_expenses = where(
            tax_unit("count_cdcc_eligible", period) > 0,
            tax_unit("dependent_care_assistance_qualified_expenses", period),
            0,
        )
        return max_(
            min_(
                benefits,
                min_(qualified_expenses, min_(dollar_cap, earned_income_limit)),
            ),
            0,
        )
