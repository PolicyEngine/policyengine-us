from policyengine_us.model_api import *
from policyengine_us.tools.section_911 import section_911_gross_exclusion


class ny_tax_unit_is_required_to_file(Variable):
    value_type = bool
    entity = TaxUnit
    label = "Required to file a New York resident income tax return"
    documentation = (
        "Models the federal filing obligation (IRC section 6012 gross-income "
        "thresholds including the pre-2018 section 6012(a)(1)(A) and (D)(ii) "
        "inclusive zero-exemption threshold for married separate claimable "
        "dependents—statute-first over 2017 Form 1040 Chart B's $5 threshold—"
        "section 6017 self-employment net earnings of $400 or more, Form 1040 "
        "Chart C special taxes requiring a federal income tax return (AMT, "
        "investment credit recapture, and unreported payroll tax; excluding "
        "standalone Form 5329 retirement penalties), and "
        "advance premium tax credit reconciliation under 26 CFR 1.6011-8(a) "
        "with the 2020 ARPA and actual-dependent-claimant exceptions) and the "
        "New York recomputed federal AGI plus New York additions test. The "
        "APTC check assumes claimable-but-unclaimed individuals with APTC "
        "enrolled themselves; if another taxpayer (such as a parent) enrolled "
        "the individual while attesting to claim them under 26 CFR 1.6011-8(a), "
        "override ny_tax_unit_is_required_to_file explicitly. Supply the filing "
        "obligation if another provision applies, such as a lump-sum "
        "distribution subject to tax under section 603."
    )
    definition_period = YEAR
    defined_for = StateCode.NY
    reference = (
        "https://www.nysenate.gov/legislation/laws/TAX/651",  # (a)(1)
        "https://www.law.cornell.edu/uscode/text/26/6012",
        "https://www.law.cornell.edu/uscode/text/26/6017",
        "https://www.ecfr.gov/current/title-26/section-1.6011-8",
        "https://www.irs.gov/pub/irs-prior/i1040gi--2017.pdf#page=9",
        "https://www.irs.gov/pub/irs-prior/i1040gi--2025.pdf#page=11",
        "https://www.irs.gov/pub/irs-prior/i8962--2025.pdf#page=3",
        "https://www.irs.gov/pub/irs-prior/p974--2020.pdf#page=8",
        "https://www.tax.ny.gov/pdf/2020/inc/it201i_2020.pdf#page=6",
    )

    def formula(tax_unit, period, parameters):
        person = tax_unit.members
        head_or_spouse = person("is_tax_unit_head_or_spouse", period)
        # IRC section 6017 requires a federal return for net earnings from
        # self-employment of $400 or more (taxable_self_employment_income is
        # zero below the $400 exemption and positive at or above $400).
        se_required = tax_unit.any(
            head_or_spouse & (person("taxable_self_employment_income", period) > 0)
        )
        # Form 1040 Chart C special taxes that trigger a federal income tax
        # return requirement regardless of gross income. Additional tax on
        # qualified retirement plans (Form 5329) can be filed standalone
        # without Form 1040 (2017 Form 1040 Chart C, p. 10; Form 5329
        # instructions, p. 1), and N.Y. Tax Law § 651(a)(1) specifically
        # references a federal income tax return.
        special_tax_required = (
            (tax_unit("unreported_payroll_tax", period) > 0)
            | (tax_unit("alternative_minimum_tax", period) > 0)
            | (tax_unit("recapture_of_investment_credit", period) > 0)
        )
        # 26 CFR 1.6011-8(a): advance PTC payments trigger a federal filing
        # obligation except in 2020 (ARPA section 9662) and except for
        # individuals actually claimed as a dependent on another taxpayer's
        # return (Form 8962 instructions, pp. 3 and 17). A claimable individual
        # who is not actually claimed is assumed to have enrolled themselves
        # and must reconcile APTC; callers modeling third-party enrollment
        # (where an attesting parent reconciles instead) should override
        # ny_tax_unit_is_required_to_file explicitly.
        p_irs = parameters(period).gov.irs.income.filing_requirement
        if p_irs.aptc_reconciliation_required:
            claimed_elsewhere = person("claimed_as_dependent_on_another_return", period)
            aptc_required = tax_unit.any(
                person("aca_advance_ptc_paid_on_eligible_estimate", period)
                & ~claimed_elsewhere
            )
        else:
            aptc_required = np.zeros(tax_unit.count, dtype=bool)
        # Before 2018 (when section 6012(a)(1) applies with a positive
        # exemption amount), federal tax_unit_is_required_to_file adds the full
        # exemption amount even for a claimable dependent whose exemption
        # amount is zero under IRC section 6012(a)(1)(D)(ii). Following the
        # statute directly, IRC section 6012(a)(1)(A)(i)-(iv), (B), (C), and
        # (D)(ii) require a return when gross income equals or exceeds (>=) the
        # limited basic standard deduction plus the age-65+ additional standard
        # deduction (excluding blindness) with zero exemption amount (including
        # 2 x $0 on a joint return when either spouse is claimable), and
        # gross_income >= 0 when filing married separately or when the other
        # spouse itemizes (2017 Form 1040 Chart B, p. 9 instead states $5;
        # statute controls).
        if not p_irs.standard_deduction_rule.applies:
            p_fed = parameters(period).gov.irs
            exemption_amount = (
                0 if p_fed.income.exemption.suspended else p_fed.income.exemption.amount
            )
            filing_status = tax_unit("filing_status", period)
            statuses = filing_status.possible_values
            separate = filing_status == statuses.SEPARATE
            joint = filing_status == statuses.JOINT
            head_claimable = tax_unit("head_is_dependent_elsewhere", period)
            spouse_claimable = tax_unit("spouse_is_dependent_elsewhere", period)
            can_be_claimed = head_claimable | spouse_claimable
            gross_income = add(
                tax_unit, period, ["irs_gross_income"]
            ) + section_911_gross_exclusion(tax_unit, period)
            aged_count = tax_unit("aged_head", period).astype(int) + tax_unit(
                "aged_spouse", period
            ).astype(int)
            # Under 2017 IRC section 6012(a)(1)(A)(i)-(iv), (B), and (D)(ii),
            # the claimable individual's exemption amount is zero (including
            # 2 x $0 on a joint return under (A)(iv) when either spouse is
            # claimable).
            dep_basic_threshold = (
                tax_unit("basic_standard_deduction", period)
                + tax_unit("bonus_guaranteed_deduction", period)
                + aged_count
                * p_fed.deductions.standard.aged_or_blind.amount[filing_status]
            )
            no_exception = separate | tax_unit("separate_filer_itemizes", period)
            person_claimable = (
                person("is_tax_unit_head", period) & tax_unit.project(head_claimable)
            ) | (
                person("is_tax_unit_spouse", period)
                & tax_unit.project(spouse_claimable)
            )
            loses_joint_ex = tax_unit.project(joint) & (
                (
                    person("is_tax_unit_head", period)
                    & tax_unit.project(spouse_claimable)
                )
                | (
                    person("is_tax_unit_spouse", period)
                    & tax_unit.project(head_claimable)
                )
            )
            own_exemption = where(person_claimable, 0, exemption_amount)
            own_gross_req = tax_unit.any(
                loses_joint_ex & (person("irs_gross_income", period) >= own_exemption)
            )
            pre_2018_dep_required = can_be_claimed & (
                (gross_income >= where(no_exception, 0, dep_basic_threshold))
                | (gross_income > tax_unit("standard_deduction", period))
                | own_gross_req
            )
        else:
            pre_2018_dep_required = np.zeros(tax_unit.count, dtype=bool)
        # Form IT-201 instructions use New York recomputed federal AGI
        # (including 2020 Form IT-558 decoupling adjustments) plus NY additions.
        income = add(tax_unit, period, ["ny_recomputed_federal_agi", "ny_additions"])
        threshold = min_(
            parameters(period).gov.states.ny.tax.income.filing_income_threshold,
            tax_unit("ny_standard_deduction", period),
        )
        return (
            tax_unit("tax_unit_is_required_to_file", period)
            | pre_2018_dep_required
            | se_required
            | special_tax_required
            | aptc_required
            | (income > threshold)
        )
