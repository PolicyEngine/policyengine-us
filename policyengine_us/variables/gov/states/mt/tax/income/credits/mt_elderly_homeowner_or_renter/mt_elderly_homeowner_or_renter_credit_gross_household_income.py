from policyengine_us.model_api import *
from policyengine_us.tools.own_entries import reported
from policyengine_us.variables.gov.irs.income.dependent_gross_income import (
    dependent_uc_exclusion,
)
from policyengine_us.variables.gov.irs.income.taxable_income.adjusted_gross_income.irs_gross_income.irs_gross_income import (
    unrelated_gross_income,
)
from policyengine_us.variables.gov.irs.income.taxable_income.adjusted_gross_income._dependent_amounts_without_line_1e import (
    add_with_amounts,
    dependent_amounts_without_line_1e,
)
from policyengine_us.variables.gov.irs.income.taxable_income.adjusted_gross_income.irs_gross_income.social_security.dependent_taxable_ss_magi import (
    PERSON_ABOVE_THE_LINE_DEDUCTIONS,
)
from policyengine_us.variables.gov.irs.income.taxable_income.adjusted_gross_income.irs_gross_income.taxable_dependent_care_benefits import (
    care_benefits_are_open,
    dependent_line_1e,
)

# Calculated amounts behind a household's income. Once one person's is
# entered, core stores zero for everybody without an entry.
CALCULATED_AMOUNTS = (
    "pre_tax_contributions",
    "elective_deferral_limit",
    "elective_deferral_contribution_scale",
    "traditional_401k_contributions",
    "traditional_403b_contributions",
    "dependent_gross_income",
    "ira_compensation",
    "traditional_ira_age_eligible",
    "traditional_ira_contributions",
    "roth_ira_contributions",
    "dependent_traditional_ira_deduction",
    "above_the_line_deductions",
    "above_the_line_deductions_person",
    "capped_qualified_tuition_expenses_ald",
    "excluded_medicaid_waiver_payments",
)

# What somebody enters for an above-the-line deduction, beside the amounts in
# PERSON_ABOVE_THE_LINE_DEDUCTIONS.
DEDUCTION_ENTRIES = [
    "self_employment_income",
    "sstb_self_employment_income",
    "farm_operations_income",
    "partnership_self_employment_net_earnings",
    "s_corp_shareholder_medicare_wages",
    "educator_expense",
    "alimony_expense",
    "health_savings_account_ald_person",
]
CHARITABLE_ENTRIES = [
    "charitable_cash_donations",
    "charitable_cash_donations_50_pct_orgs",
]
# A tax unit dependent can't take these. Their own IRA deduction is counted.
FILER_DEDUCTION_ENTRIES = [
    "student_loan_interest",
    "student_loan_interest_ald",
    "traditional_ira_contributions_desired",
    "traditional_ira_deduction",
]


class mt_elderly_homeowner_or_renter_credit_gross_household_income(Variable):
    value_type = float
    entity = Person
    label = "Montana gross household income for the elderly homeowner/renter credit"
    unit = USD
    definition_period = YEAR
    defined_for = StateCode.MT
    reference = (
        "https://law.justia.com/codes/montana/2022/title-15/chapter-30/part-23/section-15-30-2337/",
        "https://mca.legmt.gov/bills/mca/title_0150/chapter_0300/part_0230/section_0370/0150-0300-0230-0370.html",
        # 2023 Form 2 instructions, PDF pages 51-52: each household member's
        # return (line 1), nonfilers' wages (line 8), no losses (line 9).
        "https://revenue.mt.gov/files/forms/Montana-Individual-Income-Tax-Return-Form-2-Instructions/2023_Montana_Individual_Income_Tax_Return_Form_2_Instructions.pdf#page=51",
        # 2024 Schedule 2EC, line 17: income received by other members of
        # the household
        "https://revenue.mt.gov/files/forms/Montana-Individual-Income-Tax-Return-Form-2-Instructions/2024_Montana_Individual_Income_Tax_Return_Form_2_Instructions.pdf#page=48",
        # 2025 Schedule 2EC, line 1: wages from Form 1040 line 1z, which
        # include foreign earned income before the IRC 911 exclusion
        "https://revenue.mt.gov/files/forms/Montana-Individual-Income-Tax-Return-Form-2-Instructions/2025_Montana_Individual_Income_Tax_Return_Form_2_Instructions.pdf#page=45",
        # Form 2555 instructions, line 45: the exclusion goes on Schedule 1
        # line 8d as a negative amount
        "https://www.irs.gov/pub/irs-prior/i2555--2025.pdf#page=7",
        "https://www.law.cornell.edu/uscode/text/26/911",
        # The statutory federal-AGI definition remains after the 2024 form
        # began displaying separate income categories: HB191 § 1(9), p.2.
        "https://archive.legmt.gov/bills/2021/HB0199/HB0191_X.pdf#page=2",
    )

    def formula(person, period, parameters):
        p = parameters(
            period
        ).gov.states.mt.tax.income.credits.elderly_homeowner_or_renter
        sources = add(
            person,
            period,
            without_repealed_deductions(parameters, period, p.gross_income_sources),
        )
        # Gross household income counts every member's federal AGI without
        # losses (§ 15-30-2337(4), (9)(a)). The dependent's gross income is
        # omitted from this return's AGI, but their own valid non-loss
        # adjustments still belong on their own return (2023 instructions,
        # line 1). Do not subtract the parent's TaxUnit-level deductions.
        ald = parameters(period).gov.irs.ald
        deduction_variables = [
            PERSON_ABOVE_THE_LINE_DEDUCTIONS[name]
            for name in ald.deductions
            if name in PERSON_ABOVE_THE_LINE_DEDUCTIONS
            and name not in ald.filer_amounts_recorded_on_dependents
        ]
        # The shared mapping uses capped/eligible person-level deductions,
        # including the dependent's own IRA deduction. It excludes loss_ald:
        # business/capital losses never reduce Montana household income.
        # Parent-owned adoption/bond exclusions recorded on dependents
        # remain with the filer under the existing convention.
        is_dependent = person("is_tax_unit_dependent", period)
        head_or_spouse = person("is_tax_unit_head_or_spouse", period)
        own = dependent_amounts_without_line_1e(person, period, parameters)
        # A dependent's federal AGI also holds their own taxable dependent care
        # benefits (Form 1040 line 1e, zero while an exclusion is possible).
        # Count them with the IRA deduction they support. If anybody entered
        # one of the calculated amounts, a deduction or an income can be
        # missing for the others, so don't add benefits to calculated income.
        care_benefits = 0
        ira = "dependent_traditional_ira_deduction"
        if has_input_for_period(person.simulation, "dependent_gross_income", period):
            # Entered gross income already includes taxable care benefits.
            # Use the ordinary deduction with line 1e unless another dependent's
            # earnings are missing from this home's stored gross income.
            entered = reported(person, "dependent_gross_income", period)
            missing = (
                is_dependent
                & ~entered
                & (
                    (person("employment_income", period) > 0)
                    | (person("self_employment_income", period) > 0)
                    | (person("sstb_self_employment_income", period) > 0)
                    | (person("farm_operations_income", period) > 0)
                    | (person("dependent_care_employer_benefits", period) > 0)
                    | (dependent_line_1e(person, period, parameters) > 0)
                )
            )
            settled = entered & ~care_benefits_are_open(person, period, parameters)
            if ira in deduction_variables:
                own[ira] = where(
                    is_dependent & settled & ~person.household.any(missing),
                    person(ira, period),
                    own[ira],
                )
        elif not any(
            has_input_for_period(person.simulation, name, period)
            for name in CALCULATED_AMOUNTS
        ):
            # They also stay out of a home where somebody may have another
            # deduction. unrelated_gross_income leaves out a partner's, and an
            # amount that another home enters can set anybody's to zero.
            entries = DEDUCTION_ENTRIES + deduction_variables
            if "charitable_contributions_ald" in ald.deductions:
                entries = entries + CHARITABLE_ENTRIES
            deducts = person.filled_array(False)
            for name in entries:
                if name != ira:
                    deducts = deducts | (person(name, period) > 0)
            for name in FILER_DEDUCTION_ENTRIES:
                deducts = deducts | (~is_dependent & (person(name, period) > 0))
            line_1e = dependent_line_1e(person, period, parameters)
            counted = is_dependent & ~head_or_spouse & (line_1e > 0)
            counted = counted & ~person.household.any(deducts)
            # Take off the part of the IRA deduction that rests on the benefits
            # here, in whole cents, so that no fraction of a cent is left.
            if ira in deduction_variables:
                line_1e = line_1e - (np.float64(person(ira, period)) - own[ira])
            care_benefits = np.float32(counted * np.round(line_1e, 2))
        own_deductions = add_with_amounts(person, period, deduction_variables, own)
        dependent_income = is_dependent * (
            own["dependent_gross_income"]
            + care_benefits
            # MCA 15-30-2337 includes compensation excluded under IRC 85(c).
            + dependent_uc_exclusion(person, period, parameters)
            # Schedule E stays net for this credit (MCA 15-30-2337).
            - person("dependent_gross_income_expense_add_back", period)
            - own_deductions
        )
        # The income above counts only the taxable portion of Social
        # Security: a filer's in federal AGI (irs_gross_income counts people
        # who are not dependents), a dependent's in their own gross income
        # (dependent_gross_income counts people who are not the head or
        # spouse). Subtract only the part one of them counted, then add the
        # rest, so all SS is counted once per § 15-30-2337(9)(a)(viii) even
        # when a person is input as both a dependent and the head.
        social_security = person("social_security", period)
        counted_social_security = where(
            is_dependent,
            ~head_or_spouse * own["dependent_taxable_social_security"],
            person("taxable_social_security", period),
        )
        untaxed_social_security = max_(social_security - counted_social_security, 0)
        # Income is federal AGI "without regard to loss" (§ 15-30-2337(9)(a)),
        # so the business and capital losses deducted in computing federal
        # AGI are added back (2023 Elderly Homeowner/Renter Credit Schedule,
        # line 9: "The gross household income cannot be reduced by any
        # losses."). The return's losses are added once, to the head. When a
        # reform repeals the loss deduction, federal AGI holds no loss.
        head = person("is_tax_unit_head", period)
        losses = 0
        if above_the_line(parameters, period, ["loss_ald"]):
            losses = head * person.tax_unit("loss_ald", period)
        # Foreign earned income and housing amounts excluded under IRC 911
        # are nontaxable income (§ 15-30-2337(9)(a)); Schedule 2EC line 1
        # takes wages from Form 1040 line 1z, before Schedule 1 line 8d
        # subtracts the exclusion. The income inputs are the amounts left
        # after the exclusion, so the excluded amount, Form 2555 line 45, is
        # added once, to the head. section_911_excluded_income also holds the
        # line 50 foreign housing deduction, which is a deduction in figuring
        # AGI rather than income, so it comes out. A negative line 45 adds
        # nothing.
        excluded_foreign_income = head * max_(
            0,
            person.tax_unit("section_911_excluded_income", period)
            - person.tax_unit("foreign_housing_deduction", period),
        )
        # Count each person's capital gains without losses, as 2024 Schedule
        # 2EC line 7 requires ("do not include any capital losses"). Two
        # losses reduce the gains the income paths count without reaching
        # loss_ald, which holds only the capital loss deducted in AGI:
        # - a short-term loss netted against the same person's long-term gain
        #   (or the reverse) inside capital_gains;
        # - the prior-year long-term capital loss carryover, which
        #   long_term_capital_gains already includes as a loss, as Schedule D
        #   line 15 does. Adding it back gives the year's own long-term gain
        #   (as az_property_tax_credit_capital_gains does); only the gain it
        #   hid is restored, never the unused loss.
        # The long-term and short-term parts, when either is nonzero, decide
        # the gains: max(0, long-term + carryover) + max(0, short-term).
        # capital_gains can disagree with them: once it is an input for
        # anyone in a simulation, everyone without one holds its default of
        # zero, not the sum of their parts. Without parts, capital_gains is a
        # net amount supplied directly, and the gain is max(0, net +
        # carryover); the carryover is never counted as a gain the parts did
        # not show.
        carryover = max_(0, person("total_long_term_capital_loss_carryover", period))
        long_term_capital_gains = person("long_term_capital_gains", period)
        short_term_capital_gains = person("short_term_capital_gains", period)
        short_term_gains = max_(0, short_term_capital_gains)
        capital_gains = person("capital_gains", period)
        parts_supplied = (long_term_capital_gains != 0) | (
            short_term_capital_gains != 0
        )
        gains_without_losses = where(
            parts_supplied,
            max_(0, long_term_capital_gains + carryover) + short_term_gains,
            max_(0, capital_gains + carryover),
        )
        # The gains each income path already counted: irs_gross_income
        # floors the net, dependent_gross_income floors each part. The
        # difference replaces them with the gains above; it is negative only
        # when an inconsistent capital_gains input exceeds the parts. A person
        # input as both a dependent and the head is counted by neither path,
        # so nothing is restored for them.
        counted_gains = where(
            is_dependent,
            ~head_or_spouse
            * max_(
                max_(0, long_term_capital_gains) + short_term_gains,
                capital_gains,
            ),
            max_(0, capital_gains),
        )
        counted_by_a_path = ~(is_dependent & head_or_spouse)
        lost_capital_gains = counted_by_a_path * (gains_without_losses - counted_gains)

        # MCA 15-30-2337(9)(b) and Schedule 2EC line 5. Basis excludes
        # rollovers. Neither can offset another plan or another person's
        # income, even if the retirement total was entered directly.
        def exclusion(distribution, basis, rollover=0):
            return min_(max_(0, distribution), max_(0, basis) + max_(0, rollover))

        excluded = exclusion(
            person("tax_exempt_401k_distributions", period),
            person("mt_401k_recovered_basis", period),
            person("mt_401k_excluded_rollover", period),
        ) + exclusion(
            person("tax_exempt_403b_distributions", period),
            person("mt_403b_recovered_basis", period),
            person("mt_403b_excluded_rollover", period),
        )
        # Keep the open IRA question (including SEPs) unchanged from 2024.
        if p.ira_basis_applies:
            excluded = (
                excluded
                + exclusion(
                    person("tax_exempt_ira_distributions", period),
                    person("mt_ira_recovered_basis", period),
                )
                + exclusion(
                    person("tax_exempt_sep_distributions", period),
                    person("mt_sep_recovered_basis", period),
                )
            )
        retirement = person("tax_exempt_retirement_distributions", period)
        return (
            sources
            - min_(max_(0, retirement), excluded)
            + dependent_income
            + unrelated_gross_income(person, period, parameters)
            + untaxed_social_security
            + losses
            + head * person.tax_unit("net_operating_loss_deduction", period)
            + excluded_foreign_income
            + lost_capital_gains
        )
