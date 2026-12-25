from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.medicaid.income.medicaid_irs_gross_income import (
    magi_dependents,
)
from policyengine_us.variables.household.demographic.tax_unit.filing_status import (
    FilingStatus,
)


def income_excess(income, limit):
    # Allow two float32 storage steps at the limit, at most half a cent.
    difference = income - limit
    tolerance = np.minimum(2 * np.spacing(np.float32(limit)), 0.005)
    return where(abs(difference) <= tolerance, 0, difference)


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
        "From 2018, spouses sharing a home can use the joint deduction "
        "on combined income. Equality requires filing from 2026. "
        "For 2018 to 2025, a married dependent whose spouse files a separate "
        "return must file with any gross income (section 6012(f)(2)(C)). "
        "Before 2018 and from 2026, a married dependent must file, even with "
        "no gross income, if their spouse files a separate return or another "
        "taxpayer can claim their spouse (section 6012(a)(1)(A)). "
        "A spouse files a separate return here when they are a filer in "
        "another tax unit whose filing status is separate. A spouse listed as "
        "a dependent in a tax unit counts as claimed, not as filing. If that "
        "spouse also files, give them their own separate tax unit and set "
        "claimed_as_dependent_on_another_return. These spouse rules cover only "
        "dependents listed in a tax unit. A claimed person with their own tax "
        "unit gets the income tests alone."
    )
    definition_period = YEAR
    reference = (
        "https://www.law.cornell.edu/cfr/text/42/435.603#d_2",
        # Section 6012(a)(1)(A)-(D) and (f)(2).
        "https://uscode.house.gov/us/usc/t26/s6012/",
        "https://uscode.house.gov/us/usc/t26/s63/#c-5",
        "https://www.irs.gov/publications/p501",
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
        # The flag describes the taxpayer’s spouse in the claiming unit.
        spouse_itemizes = (
            ~dependent & married & person.tax_unit("separate_filer_itemizes", period)
        )

        unearned_excess = income_excess(
            unearned_income, standard.dependent.amount + additional_deduction
        )
        gross_excess = income_excess(gross_income, dependent_standard_deduction)
        earned_excess = income_excess(
            earned_income, regular_standard_deduction + additional_deduction
        )
        itemizing_spouse_excess = income_excess(
            gross_income, filing_requirement.dependent.spouse_itemizes_threshold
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
        # Section 6012(a)(1)(A) also ends the exception if "any other taxpayer
        # is entitled to an exemption for such spouse": the taxpayer whose
        # tax unit lists the spouse as a dependent, or one outside it.
        claimed = (person("is_tax_unit_dependent", period) & ~filer) | (
            in_other_tax_unit
            & person("claimable_as_dependent_on_another_return", period)
        )
        spouse_is_claimed = married & (person.marital_unit.sum(claimed) > claimed)

        # Exclude the default pairing of a dependent with their own filer.
        couple = dependent & (in_other_tax_unit | spouse_is_claimed)
        temporary_rule = filing_requirement.standard_deduction_rule.applies
        if filing_requirement.dependent.combined_income_test and couple.any():
            unit = person.marital_unit
            home = person.household.reference_entity.members_entity_id
            apart = unit.sum(home) != 2 * home
            # Section 63(c)(5): combine earnings before flooring losses.
            joint_basic = min_(
                standard.amount.JOINT,
                max_(
                    standard.dependent.amount,
                    unit.sum(worksheet_income)
                    + standard.dependent.additional_earned_income,
                ),
            )
            additions = aged_or_blind_count if temporary_rule else aged
            joint_limit = (
                joint_basic + unit.sum(additions) * standard.aged_or_blind.amount.JOINT
            )
            combined_excess = income_excess(unit.sum(gross_income), joint_limit)
            no_exception = apart | spouse_files_separately
            if temporary_rule:
                # Section 6012(f)(2)(D) tests each claimable spouse without
                # any age or blindness addition. Only positive income counts.
                unearned_over = (
                    income_excess(unearned_income, standard.dependent.amount) > 0
                )
                must_file = (gross_income > 0) & (
                    no_exception
                    | (combined_excess > 0)
                    | unit.any(claimed & unearned_over)
                )
                return where(couple, must_file, required)

            # Section 6012(a)(1)(A)(iv) replaces the individual basic test.
            # The separate strict tests in (C)(i) still apply to the dependent.
            required = where(
                couple,
                no_exception | spouse_is_claimed | (combined_excess >= 0) | over_limit,
                required,
            )
            dependent = dependent & ~couple
        if temporary_rule:
            return required

        # Under (a)(1)(A), (B) and (D)(ii) the exemption is zero and only
        # age raises the basic threshold. Without the joint-return exception,
        # a return is required even at zero gross income.
        basic_threshold = limited_basic + aged * addition
        basic_excess = income_excess(gross_income, basic_threshold)
        return where(
            dependent,
            spouse_files_separately
            | spouse_is_claimed
            | (basic_excess >= 0)
            | over_limit,
            required,
        )
