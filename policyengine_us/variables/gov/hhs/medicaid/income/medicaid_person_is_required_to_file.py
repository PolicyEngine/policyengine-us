from policyengine_us.model_api import *
from policyengine_us.variables.household.demographic.person.dependent_lives_with_spouse import (
    dependent_uses_separate_loss_limit,
)
from policyengine_us.variables.gov.hhs.medicaid.income.medicaid_irs_gross_income import (
    magi_dependents,
)
from policyengine_us.variables.gov.irs.income.dependent_gross_income import (
    gross_capital_gains,
)
from policyengine_us.variables.gov.irs.income.taxable_income.adjusted_gross_income.irs_gross_income.social_security.dependent_tax_exempt_social_security import (
    dependent_magi_adjustment,
    dependent_magi_taxable_social_security,
)
from policyengine_us.variables.gov.irs.income.taxable_income.adjusted_gross_income.irs_gross_income.social_security.dependent_taxable_social_security import (
    taxable_social_security_amount,
)
from policyengine_us.variables.gov.states.de.dss.poc.de_poc_countable_income import (
    reported,
)
from policyengine_us.variables.household.demographic.tax_unit.filing_status import (
    FilingStatus,
)


def own_joint_and_apart_taxable_benefits(person, period, parameters, dependent):
    """A person's taxable Social Security as medicaid_irs_gross_income counts
    it, their part of what a joint return with their spouse would tax, and what
    their own return would tax if they lived apart from their spouse all year."""
    irs = parameters(period).gov.irs
    if "taxable_social_security" not in irs.gross_income.sources:
        return tuple(person.filled_array(0.0) for _ in range(3))
    own = where(
        dependent,
        dependent_magi_taxable_social_security(person, period, parameters),
        max_(0, person("taxable_social_security", period)),
    )
    # IRC 86(b)(2) modified AGI: a dependent's own, or that of the return a
    # spouse heads in a tax unit of their own.
    modified_agi = (
        person("dependent_taxable_ss_magi", period)
        + dependent * dependent_magi_adjustment(person, period, parameters)
        + person("is_tax_unit_head", period)
        * person.tax_unit("taxable_ss_magi", period)
    )
    # Add the spouses' amounts in whole cents, in 64 bits.
    couple = person.marital_unit
    benefits = np.round(person("social_security", period).astype(np.float64), 2)
    modified_agi = np.round(modified_agi.astype(np.float64), 2)
    couple_benefits = max_(0, couple.sum(benefits))
    couple_modified_agi = couple.sum(modified_agi)
    sources = irs.gross_income.sources
    if "capital_gains" in sources and "loss_ald" in irs.ald.deductions:
        # IRC 1211(b): a joint return nets both spouses' capital gains and
        # losses and deducts up to one joint limit. Each modified AGI above
        # nets only the person's own, within their own limit.
        limit = irs.ald.loss.capital.max
        net_gains = person("capital_gains", period).astype(np.float64)
        if "non_sch_d_capital_gains" in sources:
            net_gains += max_(0, person("non_sch_d_capital_gains", period))
        net_gains = np.round(net_gains, 2)
        separate_limit = dependent_uses_separate_loss_limit(person, period)
        own_limit = where(separate_limit, limit.SEPARATE, limit.SINGLE)
        couple_modified_agi += max_(couple.sum(net_gains), -limit.JOINT)
        couple_modified_agi -= couple.sum(max_(net_gains, -own_limit))
    p = irs.social_security.taxability
    joint = taxable_social_security_amount(
        p,
        couple_benefits,
        couple_modified_agi,
        p.threshold.base.main.JOINT,
        p.threshold.adjusted_base.main.JOINT,
    )
    # IRC 86(c)(1)(A) and (C)(ii): the base is $25,000, not zero, for a married
    # person who files separately and lives apart from their spouse all year.
    apart = taxable_social_security_amount(
        p,
        max_(0, benefits),
        modified_agi,
        p.threshold.base.main.SEPARATE,
        p.threshold.adjusted_base.main.SEPARATE,
    )
    # Split by benefits, as taxable_social_security does. Net repayments have
    # no share.
    share = min_(max_(0, benefits) / max_(couple_benefits, 0.01), 1)
    return own.astype(np.float64), np.round(joint, 2) * share, np.round(apart, 2)


class medicaid_person_is_required_to_file(Variable):
    value_type = bool
    entity = Person
    label = "Person is required to file for Medicaid MAGI child/dependent income rules"
    documentation = (
        "Test earned, unearned and gross income against the dependent filing "
        "thresholds. Dependents in units with matching roles exclude qualified "
        "Medicaid waiver payments from earned income and from the earned "
        "part of gross income. Under section 6012(a)(1), reaching the "
        "limited basic deduction plus the age addition requires filing. "
        "For 2018 to 2025, a married dependent must file with any gross "
        "income if their spouse files separately. Whether one or both are claimed, "
        "the same applies if their combined gross income exceeds their "
        "joint standard deduction or a claimable spouse's unearned income "
        "exceeds the dependent floor, or if they don't share a home (section "
        "6012(f)(2)(A)-(D)). For a couple filing no return the model uses "
        "the Social Security taxable on a joint return for both tests. "
        "Publication 501, Table 1, note ** does not settle this choice. If "
        "none of this applies, the dependent need not file. Spouses share a "
        "home if both are in one household, unless dependent_lives_with_spouse "
        "is entered as false for one and as true for neither. If neither "
        "answer is entered, their marital unit and separation status "
        "decide. With two homes, "
        "Social Security counts as for "
        "spouses who lived apart all year. A spouse entered as is_separated, "
        "is_separated_under_decree or UNMARRIED in dependent_marital_status "
        "counts as unmarried in this rule, so only each person's own limits "
        "apply. "
        "Before 2018 and from 2026, a married dependent must file, even with "
        "no gross income, if their spouse files a separate return or another "
        "taxpayer can claim their spouse (section 6012(a)(1)(A)). "
        "From 2026 the joint exception requires a shared home and combined "
        "income strictly below the joint basic deduction plus age additions. "
        "The individual excess tests still apply. Before 2018 the model "
        "does not test combined income. A filer in another tax unit with "
        "status SEPARATE makes a separate return here. Missing status can "
        "default to SINGLE. From 2018, for both claimed and unclaimed spouses, "
        "tax_unit_is_filer or would_file_taxes_voluntarily set to true, or "
        "advance premium tax credits paid for anyone in the unit (26 CFR "
        "1.6011-8), also identifies a separate return "
        "when the spouse heads their own nonjoint unit. From 2018, a claimed "
        "or unclaimed spouse with at least $400 of net self-employment "
        "earnings files separately under sections 6017 and 152(b)(2). "
        "This test applies when both spouses have gross income. "
        "For a claimed spouse heading their own unit, also set "
        "claimed_as_dependent_on_another_return. These spouse rules cover only "
        "dependents listed in a tax unit. A claimed person with their own tax "
        "unit gets the income tests alone."
    )
    definition_period = YEAR
    reference = (
        "https://www.law.cornell.edu/cfr/text/42/435.603#d_2",
        # Section 6012(a)(1)(A)-(D) and (f)(2)(A)-(D).
        "https://uscode.house.gov/us/usc/t26/s6012/",
        "https://uscode.house.gov/us/usc/t26/s63/#c-5",
        "https://uscode.house.gov/us/usc/t26/s6017/",
        "https://uscode.house.gov/us/usc/t26/s152/",
        "https://www.law.cornell.edu/cfr/text/26/1.6011-8",
        "https://www.irs.gov/publications/p501",
        "https://www.irs.gov/pub/irs-prior/p501--2025.pdf#page=2",
        "https://www.irs.gov/pub/irs-prior/p501--2025.pdf#page=4",
        # Form 1040 instructions: line 1a is Form(s) W-2, box 1 (PDF page 23),
        # which leaves out elective deferrals (page 25); the Standard
        # Deduction Worksheet for Dependents' earned income subtracts Schedule
        # 1, line 15 (page 35).
        # PDF pages 23, 25, 35
        "https://www.irs.gov/pub/irs-prior/i1040gi--2025.pdf#page=23",
    )

    def formula(person, period, parameters):
        standard = parameters(period).gov.irs.deductions.standard
        filing_requirement = parameters(period).gov.irs.income.filing_requirement
        gross_income = person("medicaid_irs_gross_income", period)
        if parameters(period).gov.contrib.ubi_center.basic_income.taxable:
            gross_income = gross_income + max_(0, person("basic_income_person", period))
        # Earned income is figured as on the IRS dependent worksheet, which
        # sets the limited standard deduction the gross income test compares
        # against: W-2 box 1 wages (which leave out elective deferrals) plus
        # earned disability benefits and business and farm income, minus
        # deductible self-employment tax, and not below zero.
        dependent = magi_dependents(person, period)
        excluded = dependent * person("excluded_medicaid_waiver_payments", period)
        worksheet_income = (
            person("standard_deduction_worksheet_earned_income_person", period)
            - excluded
        )
        earned_income = max_(worksheet_income, 0)
        # Unearned income is gross income other than earned income (IRS Pub.
        # 501, Table 2). Gross income counts each source's positive amount, so
        # subtract those sources' positive amounts: a business loss does not
        # turn other income into unearned income.
        earned_gross_income = 0
        for source in filing_requirement.dependent.earned_income_sources:
            earned_gross_income += max_(0, person(source, period))
        earned_gross_income += person("earned_disability_benefits", period) - excluded
        unearned_income = max_(0, gross_income - earned_gross_income)

        married = person.marital_unit.nb_persons() == 2
        filing_status = where(married, FilingStatus.SEPARATE, FilingStatus.SINGLE)
        aged = person("age", period.this_year) >= standard.aged_or_blind.age_threshold
        addition = standard.aged_or_blind.amount[filing_status]
        aged_or_blind_count = aged.astype(int) + person("is_blind", period).astype(int)
        additional_deduction = addition * aged_or_blind_count
        regular_standard_deduction = standard.amount[filing_status]
        limited_basic = min_(
            regular_standard_deduction,
            max_(
                standard.dependent.amount,
                standard.dependent.additional_earned_income + earned_income,
            ),
        )
        dependent_standard_deduction = limited_basic + additional_deduction
        # The claimant's itemizing spouse is not the dependent's spouse.
        spouse_itemizes = (
            ~dependent & married & person.tax_unit("separate_filer_itemizes", period)
        )

        # Each income less its limit, to the cent: a stored total can be a
        # fraction of a cent off.
        unearned_excess = np.round(
            unearned_income - (standard.dependent.amount + additional_deduction), 2
        )
        gross_excess = np.round(gross_income - dependent_standard_deduction, 2)
        earned_excess = np.round(
            earned_income - (regular_standard_deduction + additional_deduction), 2
        )
        itemizing_spouse_excess = np.round(
            gross_income - filing_requirement.dependent.spouse_itemizes_threshold, 2
        )

        # Section 6012(a)(1)(C)(i) retains both strict comparisons.
        over_limit = (unearned_excess > 0) | (gross_excess > 0)
        required = (
            (spouse_itemizes & (itemizing_spouse_excess >= 0))
            | over_limit
            | (earned_excess > 0)
        )

        # A default marital unit can pair a parent with a child, so a filer in
        # this person's own tax unit is not treated as their spouse.
        # is_aca_filer finds a filer under 18 when no roles are entered.
        tax_unit = person.tax_unit.reference_entity.members_entity_id
        spouse_tax_unit = person.marital_unit.sum(tax_unit) - tax_unit
        in_other_tax_unit = married & (spouse_tax_unit != tax_unit)
        filer = person("is_aca_filer", period)
        separate = filer & (
            person.tax_unit("filing_status", period) == FilingStatus.SEPARATE
        )
        spouse_files_separately = in_other_tax_unit & (
            person.marital_unit.sum(separate) > separate
        )

        # A spouse can be claimed in their own tax unit or by someone else.
        claimed = (person("is_tax_unit_dependent", period) & ~filer) | (
            in_other_tax_unit
            & person("claimable_as_dependent_on_another_return", period)
        )
        spouse_is_claimed = married & (person.marital_unit.sum(claimed) > claimed)

        temporary_rule = filing_requirement.standard_deduction_rule.applies
        # Exclude default pairings with the dependent's own filer and
        # legal separations (section 7703(a)(2)).
        status = person("dependent_marital_status", period)
        separated = person.marital_unit.any(
            person("is_separated", period)
            | person("is_separated_under_decree", period)
            | (status == status.possible_values.UNMARRIED)
        )
        home = person.household.reference_entity.members_entity_id
        different_homes = person.marital_unit.sum(home) != 2 * home
        # Another family's entry makes missing ones false (policyengine-core
        # #810), so only this couple's own entries can say they live apart.
        entered = reported(person, "dependent_lives_with_spouse", period)
        together = ~person.marital_unit.any(entered) | person.marital_unit.any(
            person("dependent_lives_with_spouse", period)
        )
        couple = dependent & (spouse_is_claimed | in_other_tax_unit) & ~separated
        combined = filing_requirement.dependent.combined_income_test and couple.any()
        if temporary_rule or combined:
            # Section 6012(f)(2)(A): apply the dependent worksheet once to
            # the couple. Round each person's amounts before adding them.
            # Social Security counts as on a joint return, whose base amount
            # is $32,000, not as on a separate return by each spouse. One
            # spouse's business loss lowers the couple's earned income, as on
            # the worksheet of a joint return, but not its gross income.
            own_benefits, joint_benefits, apart_benefits = (
                own_joint_and_apart_taxable_benefits(
                    person, period, parameters, dependent
                )
            )
            other_gross = gross_income.astype(np.float64) - own_benefits
            if "capital_gains" in parameters(period).gov.irs.gross_income.sources:
                # Gross income counts an unclaimed spouse's gains before losses too.
                net_gains = max_(0, person("capital_gains", period))
                other_gross = other_gross + where(
                    dependent, 0, gross_capital_gains(person, period) - net_gains
                )
            other_gross = np.round(other_gross, 2)
            joint_gross = person.marital_unit.sum(other_gross + joint_benefits)
            joint_earned = person.marital_unit.sum(
                np.round(worksheet_income.astype(np.float64), 2)
            )
            joint_basic = min_(
                standard.amount.JOINT,
                max_(
                    standard.dependent.amount,
                    joint_earned + standard.dependent.additional_earned_income,
                ),
            )
            additions = aged_or_blind_count if temporary_rule else aged
            joint_deduction = joint_basic + (
                standard.aged_or_blind.amount.JOINT * person.marital_unit.sum(additions)
            )
            joint_excess = np.round(joint_gross - joint_deduction, 2)
            # Both spouses must share a home at year end.
            apart = different_homes | ~together
            # A section 6017 return defeats (C) for the other spouse.
            # Only if that spouse has gross income must they file in turn,
            # defeating (C) for the self-employed spouse as well.
            se_return = person.marital_unit.any(
                person("taxable_self_employment_income", period) > 0
            ) & (person.marital_unit.sum(gross_income > 0) == 2)
            # A calculated filing decision can depend on credits that
            # depend on this test. Only an entered return, a choice to file or
            # advance credits to reconcile establish (C).
            files = person.tax_unit(
                "would_file_taxes_voluntarily", period
            ) | person.tax_unit.any(
                person("aca_advance_ptc_paid_on_eligible_estimate", period)
            )
            if has_input_for_period(person.simulation, "tax_unit_is_filer", period):
                files = files | person.tax_unit("tax_unit_is_filer", period)
            entered_return = person.marital_unit.any(
                in_other_tax_unit
                & person("is_tax_unit_head", period)
                & (person.tax_unit.sum(person("is_tax_unit_head", period)) == 1)
                & (person.tax_unit("filing_status", period) != FilingStatus.JOINT)
                & files
            )

        if temporary_rule:
            # (D) gives neither spouse an age or blindness addition.
            joint_unearned = max_(0, other_gross + joint_benefits - earned_gross_income)
            either_over_limit = person.marital_unit.any(
                claimed & (np.round(joint_unearned, 2) > standard.dependent.amount)
            )
            exception_fails = (
                spouse_files_separately
                | entered_return
                | se_return
                | apart
                | (joint_excess > 0)
                | either_over_limit
            )
            own_gross = where(apart, other_gross + apart_benefits, gross_income)
            # Publication 501 Table 2 uses individual limits. Section
            # 6012(f)(2) can require or excuse filing in either direction.
            return where(
                (dependent & spouse_files_separately) | couple,
                exception_fails & (own_gross > 0),
                required,
            )

        # Under (a)(1)(A), (B) and (D)(ii) the exemption is zero and only
        # age raises the basic threshold. Without the joint-return exception,
        # a return is required even at zero gross income.
        basic_threshold = limited_basic + aged * addition
        basic_excess = np.round(gross_income - basic_threshold, 2)
        meets_threshold = basic_excess >= 0
        if combined:
            # Section 6012(a)(1)(A)(iv) replaces only the basic test.
            # The individual excess tests in (C)(i) still apply.
            meets_threshold = where(
                couple,
                entered_return | se_return | apart | (joint_excess >= 0),
                meets_threshold,
            )
        return where(
            dependent,
            spouse_files_separately | spouse_is_claimed | meets_threshold | over_limit,
            required,
        )
