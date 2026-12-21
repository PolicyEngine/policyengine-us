from policyengine_us.model_api import *
from policyengine_us.variables.gov.irs.credits.cdcc.min_head_spouse_earned import (
    lesser_head_spouse_earned,
)
from policyengine_us.variables.gov.irs.income.adjusted_earnings import (
    earnings_before_zero_floor,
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
        "https://uscode.house.gov/us/usc/t26/s129/#a-2",  # Dollar cap.
        "https://uscode.house.gov/us/usc/t26/s129/#a-2-C",  # Marital status.
        "https://uscode.house.gov/us/usc/t26/s129/#b",  # Earned income limit.
        # ARPA section 9632 temporarily increased the cap for 2021.
        "https://www.govinfo.gov/content/pkg/PLAW-117publ2/pdf/PLAW-117publ2.pdf#page=158",
        # Form 2441 Part III lines 12-26 compute the excluded benefit.
        "https://www.irs.gov/pub/irs-prior/f2441--2017.pdf#page=2",
        "https://www.irs.gov/pub/irs-prior/f2441--2021.pdf#page=2",
        "https://www.irs.gov/pub/irs-prior/f2441--2025.pdf#page=2",
        "https://www.irs.gov/instructions/i2441",
    )

    def formula(tax_unit, period, parameters):
        # Total employer-provided dependent care benefits of the filers (head
        # and spouse; Form 2441 line 12, W-2 box 10). A dependent's own
        # employer benefits belong on the dependent's separate return.
        person = tax_unit.members
        benefits = tax_unit.sum(
            where(
                person("is_tax_unit_head_or_spouse", period),
                person("dependent_care_employer_benefits", period),
                0,
            )
        )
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
        # Under IRC §§ 32(c)(2) and 1402(a), earned income includes net
        # earnings from Schedule F farm operations and active partnership SE
        # earnings in addition to wages and Schedule C profit.
        sim = tax_unit.simulation
        is_head = person("is_tax_unit_head", period)
        is_spouse = person("is_tax_unit_spouse", period)
        excluded_mw = person("excluded_medicaid_waiver_payments", period)
        on_line_1z = person(
            "elects_medicaid_waiver_payments_in_earned_income", period
        ) | person("elects_medicaid_waiver_payments_in_actc_earned_income", period)
        taxable_wages = (
            person("irs_employment_income", period) - excluded_mw * ~on_line_1z
        )
        fed_raw = earnings_before_zero_floor(person, period, parameters, taxable_wages)
        fed_base = max_(0, fed_raw)
        full_raw = (
            fed_raw
            + person("farm_operations_income", period)
            + person("partnership_self_employment_net_earnings", period)
        )
        full_base = max_(0, full_raw)
        fed_head = tax_unit.sum(is_head * fed_base)
        fed_spouse = tax_unit.sum(is_spouse * fed_base)
        full_head = tax_unit.sum(is_head * full_base)
        full_spouse = tax_unit.sum(is_spouse * full_base)
        calc_limit = lesser_head_spouse_earned(
            tax_unit, period, parameters, full_head, full_spouse
        )
        min_supplied = has_input_for_period(sim, "min_head_spouse_earned", period)
        head_supplied = has_input_for_period(sim, "head_earned", period)
        spouse_supplied = has_input_for_period(sim, "spouse_earned", period)
        adj_supplied = has_input_for_period(sim, "adjusted_earnings", period)
        if min_supplied:
            fed_min = lesser_head_spouse_earned(
                tax_unit, period, parameters, fed_head, fed_spouse
            )
            earned_income_limit = max_(
                calc_limit + (tax_unit("min_head_spouse_earned", period) - fed_min),
                0,
            )
        elif head_supplied or spouse_supplied or adj_supplied:
            h_val = (
                max_(
                    0,
                    tax_unit.sum(is_head * full_raw)
                    + (tax_unit("head_earned", period) - fed_head),
                )
                if (head_supplied or adj_supplied)
                else full_head
            )
            s_val = (
                max_(
                    0,
                    tax_unit.sum(is_spouse * full_raw)
                    + (tax_unit("spouse_earned", period) - fed_spouse),
                )
                if (spouse_supplied or adj_supplied)
                else full_spouse
            )
            earned_income_limit = lesser_head_spouse_earned(
                tax_unit, period, parameters, h_val, s_val
            )
        else:
            earned_income_limit = calc_limit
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
