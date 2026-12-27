from policyengine_us.model_api import *


# The annual totals among Wyoming's income sources and the parts that each one adds.
# test_wy_lieap_income_parts.py keeps this list in step with those variables.
# The formula adds the kinds of Social Security, next to where it counts them.
INCOME_PARTS = {
    "employment_income": (
        "employment_income_before_lsr",
        "employment_income_behavioral_response",
        "employer_payroll_tax_fixed_employer_cost_change",
    ),
    "self_employment_income": (
        "self_employment_income_before_lsr",
        "self_employment_income_behavioral_response",
    ),
    "sstb_self_employment_income": (
        "sstb_self_employment_income_before_lsr",
        "sstb_self_employment_income_behavioral_response",
    ),
    "partnership_s_corp_income": (
        "partnership_income",
        "s_corp_income",
    ),
    "pension_income": (
        "tax_exempt_pension_income",
        "taxable_pension_income",
    ),
    "military_retirement_income": (
        "military_retirement_pay",
        "military_retirement_pay_survivors",
    ),
    "retirement_distributions": (
        "taxable_retirement_distributions",
        "tax_exempt_retirement_distributions",
    ),
    "ordinary_dividend_income": (
        "qualified_dividend_income",
        "non_qualified_dividend_income",
    ),
    "interest_income": (
        "tax_exempt_interest_income",
        "taxable_interest_income",
    ),
    "tax_exempt_pension_income": (
        "tax_exempt_public_pension_income",
        "tax_exempt_private_pension_income",
    ),
    "taxable_pension_income": (
        "taxable_public_pension_income",
        "taxable_private_pension_income",
    ),
    "taxable_retirement_distributions": (
        "taxable_ira_distributions",
        "taxable_401k_distributions",
        "taxable_sep_distributions",
        "taxable_403b_distributions",
        "keogh_distributions",
    ),
    "tax_exempt_retirement_distributions": (
        "tax_exempt_ira_distributions",
        "tax_exempt_401k_distributions",
        "tax_exempt_sep_distributions",
        "tax_exempt_403b_distributions",
    ),
}


class wy_lieap_countable_income(Variable):
    value_type = float
    entity = SPMUnit
    definition_period = YEAR
    unit = USD
    label = "Wyoming LIEAP countable income"
    documentation = (
        "Annual income approximates current monthly income. All members' otherwise "
        "countable income is retained, including members excluded from household "
        "size by immigration status. Following FY2026 plan section 1.9, all "
        "under-18 earnings, TANF and child support received are excluded; "
        "identifiable lump sums are excluded under rule 8(a)(ii)(L). As a "
        "modeling assumption, total veterans benefits proxy service-connected "
        "disability payments and receive one household-size poverty exclusion "
        "per SPM unit. "
        "This proxy can understate income from other kinds of VA benefits. "
        "Annual source inputs cannot distinguish embedded lump sums, exempt "
        "reimbursements or irregular receipts; supply countable income directly "
        "when those adjustments are known. Social Security counts net of the "
        "Medicare Part B premium the person pays."
    )
    reference = (
        # FY2026 State Plan, section 1.9, PDF pages 5-6.
        "https://dfs.wyo.gov/wp-content/uploads/2025/10/FFY2026-LIEAP-State-Model-Plan.pdf#page=5",
        # Rules 3(w) and 3(nn).
        "https://www.law.cornell.edu/regulations/wyoming/agency-049/subagency-0024/chapter-1/049-1-Wyo-Code-R-SSSS-1-3",
        # Rule 8(a).
        "https://www.law.cornell.edu/regulations/wyoming/agency-049/subagency-0024/chapter-1/049-1-Wyo-Code-R-SSSS-1-8",
    )
    defined_for = StateCode.WY

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.states.wy.dfs.lieap.income
        person = spm_unit.members

        parts_of = {
            **INCOME_PARTS,
            "social_security": (
                "social_security_dependents",
                "social_security_disability",
                "social_security_retirement",
                "social_security_survivors",
            ),
        }

        # Round each annual source before summing. Keep whole cents in
        # double precision through the person and household calculations.
        def cents(source):
            # Annual totals such as pensions can lose a cent even before
            # household aggregation. Respect inputs at every level, including
            # taxable and exempt subtotals. Floor only the complete source.
            parts = parts_of.get(source)
            if (
                parts is not None
                and person.simulation._get_recorded_input_array(source, period) is None
            ):
                return sum(cents(part) for part in parts)
            return np.rint(person(source, period).astype(np.float64) * 100)

        def annual_cents(monthly_threshold):
            # Whole cents below the threshold, without binary noise.
            return np.floor(np.round(monthly_threshold * MONTHS_IN_YEAR * 100, 4))

        # Supplied net business income approximates allowable expenses.
        # Separate business and rental losses cannot offset positive sources.
        earned = 0
        for source in p.earned_sources:
            earned = earned + max_(cents(source), 0)
        support_paid = max_(cents("child_support_expense"), 0)
        # The input does not identify court orders or monthly regularity.
        # Deduct only from this payer's earnings, never another member's.
        earned = where(
            person("age", period) >= p.earned_income_min_age,
            max_(earned - support_paid, 0),
            0,
        )
        gifts = max_(cents("financial_assistance"), 0)
        unearned = 0
        for source in p.unearned_sources:
            amount = max_(cents(source), 0)
            if source == "strike_benefits":
                # Rule 8(a)(ii)(D) exempts gifts of $30 or less in the month
                # of payment. The annual inputs don't give the month, so
                # strike benefits identified as gifts are exempt up to the
                # most that can be exempt in a year. Gifts above twelve
                # thresholds have at least one month above the threshold,
                # which counts in full and leaves eleven months at most.
                identified = min_(max_(cents("tax_exempt_strike_benefits"), 0), amount)
                threshold = p.gift_monthly_threshold
                exempt = where(
                    identified > annual_cents(threshold),
                    annual_cents(threshold * (MONTHS_IN_YEAR - 1) / MONTHS_IN_YEAR),
                    identified,
                )
                amount -= exempt
            unearned = unearned + amount
        # Rules 8(a)(ii)(U) exempt "Medicare deducted from SSA", and plan section
        # 1.9 counts Social Security excluding the Medicare deduction.
        # medicare_part_b_premium is zero for a person who is not enrolled and
        # excludes the share a Medicare Savings Program pays.
        premium = cents("medicare_part_b_premium")
        social_security = max_(cents("social_security") - premium, 0)

        # These are thresholds, not deductions. Annualization assumes
        # constant monthly receipts; interest and gifts are assessed separately.
        interest = max_(cents("interest_income"), 0)
        countable_interest = where(
            interest > annual_cents(p.interest_monthly_threshold),
            interest,
            0,
        )
        countable_gifts = where(
            gifts > annual_cents(p.gift_monthly_threshold), gifts, 0
        )
        guideline = spm_unit("wy_lieap_fpg", period)
        # Modeling assumption: total VA income, one exclusion per SPM unit.
        # Do not apply a separate allowance to each veteran, spouse or dependent.
        veterans = spm_unit.sum(max_(cents("veterans_benefits"), 0))
        veterans_exclusion = guideline.astype(np.float64) * p.veterans_fpg_rate * 100
        countable_veterans = max_(veterans - veterans_exclusion, 0)
        return (
            spm_unit.sum(
                earned
                + unearned
                + social_security
                + countable_interest
                + countable_gifts
            )
            + countable_veterans
        ) / 100
