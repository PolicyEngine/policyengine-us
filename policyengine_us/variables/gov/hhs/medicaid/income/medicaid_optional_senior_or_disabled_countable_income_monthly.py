from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.medicaid.eligibility.categories.is_209b_ssi_recipient_for_medicaid import (
    receives_ssi_for_209b_medicaid,
)
from policyengine_us.variables.gov.hhs.medicaid.income._apply_medicaid_optional_senior_or_disabled_exclusions import (
    _apply_medicaid_optional_senior_or_disabled_exclusions,
)
from policyengine_us.variables.gov.hhs.medicaid.income._medicaid_senior_or_disabled_marital_unearned_income import (
    medicaid_senior_or_disabled_marital_unearned_income,
)
from policyengine_us.variables.gov.hhs.medicaid.income._medicaid_senior_or_disabled_in_kind_support import (
    medicaid_senior_or_disabled_in_kind_support,
)
from policyengine_us.variables.gov.ssa.ssi.eligibility.income._annual_input import (
    annual_input,
)
from policyengine_us.variables.gov.ssa.ssi.eligibility.resources.deemed._ssi_spouses import (
    _ssi_couple_income,
    _ssi_couple_total,
    _ssi_spouse_index,
)
from policyengine_us.variables.gov.states.de.dss.poc.de_poc_countable_income import (
    reported,
)
from policyengine_us.variables.gov.states.il.dhs.aabd.income.earned.il_aabd_earned_income_after_exemption_person import (
    apply_earnings_schedule,
)


class medicaid_optional_senior_or_disabled_countable_income_monthly(Variable):
    value_type = float
    entity = Person
    label = "Countable income for Medicaid's optional senior or disabled pathway"
    unit = USD
    definition_period = MONTH
    reference = (
        "https://www.law.cornell.edu/uscode/text/42/1396a#m",
        "https://www.law.cornell.edu/cfr/text/42/435.601",
        "https://secure.ssa.gov/poms.nsf/lnx/0500820510",
        "https://www.kff.org/medicaid/medicaid-financial-eligibility-for-seniors-and-people-with-disabilities-findings-from-a-50-state-survey/",
        # Missouri MHABD budgeting order and rounding
        "https://dssmanuals.mo.gov/mo-healthnet-for-the-aged-blind-and-disabled/0805-000-00/0805-015-00/",
        "https://dssmanuals.mo.gov/mo-healthnet-for-the-aged-blind-and-disabled/0805-000-00/0805-015-00/0805-015-25/",
        "https://dssmanuals.mo.gov/mo-healthnet-for-the-aged-blind-and-disabled/0805-000-00/0805-015-00/0805-015-40/",
        # California ABD FPL disregard and Part B and health insurance premium
        # deductions
        "https://www.dhcs.ca.gov/services/medi-cal/eligibility/letters/Documents/c00-57.pdf#page=3",
        "https://www.dhcs.ca.gov/services/medi-cal/eligibility/letters/Documents/20-24.pdf#page=3",
        "https://www.dhcs.ca.gov/services/medi-cal/eligibility/letters/Documents/20-18.pdf#page=2",
        "https://www.law.cornell.edu/regulations/california/22-CCR-50555.2",
        "https://www.law.cornell.edu/uscode/text/42/1395r#i",
        "https://www.law.cornell.edu/cfr/text/20/416.1163",
        # Illinois MANG(AABD) unearned income, exemptions and employment expenses
        "https://www.law.cornell.edu/regulations/illinois/Ill-Admin-Code-tit-89-SS-120.330",
        "https://www.law.cornell.edu/regulations/illinois/Ill-Admin-Code-tit-89-SS-120.335",
        "https://www.law.cornell.edu/regulations/illinois/Ill-Admin-Code-tit-89-SS-120.340",
        "https://www.law.cornell.edu/regulations/illinois/Ill-Admin-Code-tit-89-SS-120.360",
        "https://www.law.cornell.edu/regulations/illinois/Ill-Admin-Code-tit-89-SS-120.362",
        "https://www.law.cornell.edu/regulations/illinois/Ill-Admin-Code-tit-89-SS-120.370",
        "https://www.law.cornell.edu/regulations/illinois/Ill-Admin-Code-tit-89-SS-120.372",
        # PDF pages 3-4
        "https://tax.illinois.gov/content/dam/soi/en/web/tax/forms/withholding/documents/2026/il-700-t.pdf#page=3",
        "https://tax.illinois.gov/questionsandanswers/answer.99.html",
        # Section 209(b) states deduct SSI payments from income
        "https://www.law.cornell.edu/cfr/text/42/435.121",
        # One-third of a child's support payments: SSI, Minnesota, Virginia
        "https://www.ecfr.gov/current/title-20/section-416.1124#p-416.1124(c)(11)",
        "https://hcopub.dhs.state.mn.us/epm/2_3_3_3_2_2.htm",
        "https://www.dmas.virginia.gov/media/mghpujpo/m05-1-1-26.pdf#page=64",
    )

    def formula(person, period, parameters):
        supplied = annual_input(
            person, period, "medicaid_optional_senior_or_disabled_countable_income"
        )
        if supplied is not None:
            return supplied / MONTHS_IN_YEAR

        exclusion = _ssi_couple_income(
            person, period, "ssi_blind_or_disabled_working_student_exclusion_monthly"
        )
        earned_income = max_(0, person("ssi_marital_earned_income", period) - exclusion)

        # A couple's unearned income is combined as SSI combines it. It holds
        # the interest and dividends SSI excludes where the state counts them.
        # A supplied ssi_marital_unearned_income is used as given.
        total_unearned_income = medicaid_senior_or_disabled_marital_unearned_income(
            person, period
        ) + (
            person(
                "medicaid_optional_senior_or_disabled_unearned_income_deemed_from_ineligible_parent_monthly",
                period,
            )
            + medicaid_senior_or_disabled_in_kind_support(
                person, period, parameters, optional_pathway=True
            )
        )

        couple_computation = person("ssi_couple_computation_applies", period)
        state = person.household("state_code_str", period)
        p = parameters(
            period
        ).gov.hhs.medicaid.eligibility.categories.senior_or_disabled.income
        income_disregard = where(
            couple_computation,
            p.disregard.couple[state],
            p.disregard.individual[state],
        )
        personal_countable = (
            _apply_medicaid_optional_senior_or_disabled_exclusions(
                earned_income * MONTHS_IN_YEAR,
                total_unearned_income * MONTHS_IN_YEAR,
                state,
                income_disregard,
                parameters,
                period,
            )
            / MONTHS_IN_YEAR
        )
        if np.any(state == "IL"):
            il_countable = _illinois_countable_income(
                person, period, parameters, couple_computation
            )
            personal_countable = where(state == "IL", il_countable, personal_countable)

        # 22 CCR 50555.2 deducts person-paid premiums, Part B only when the
        # person pays it. From 12/2020 (ACWDL 20-18, 20-24) CA disregards Part B
        # "regardless of how the premium is paid": swap the person-paid Part B
        # in the shared aggregate for the individual's full Part B premium, the
        # base premium plus any IRMAA (42 USC 1395r(i)), whoever pays it.
        # Only a Part B enrollee (medicare_part_b_enrolled) has a Part B
        # premium to disregard.
        # NOTE: ACWDL 20-24 Example 5 also deducts a non-applicant spouse's
        # premiums. Spousal income here follows SSI deeming (20 CFR 416.1163),
        # so that premium is not modeled, nor is MC 176's maintenance need
        # deduction for the spouse (lines 19 and 21; issue 10543).
        # Premiums are counted before the Medicaid Part B buy-in, which starts
        # only once Medicaid finds the person eligible (42 USC 1395v(d)(2)(C)).
        part_b_enrolled = person("medicare_part_b_enrolled", period)
        paid_premiums = (
            person("medicaid_eligibility_health_insurance_premiums", period.this_year)
            / MONTHS_IN_YEAR
        )
        paid_part_b = (
            person("medicare_part_b_premium_before_buy_in", period.this_year)
            / MONTHS_IN_YEAR
        ) * part_b_enrolled
        full_part_b = (
            person("gross_medicare_part_b_premium", period.this_year) / MONTHS_IN_YEAR
        ) * part_b_enrolled
        disregards_part_b = p.disregards_medicare_part_b_premium[state].astype(bool)
        own_premiums = where(
            disregards_part_b,
            max_(paid_premiums - paid_part_b, 0) + full_part_b,
            paid_premiums,
        )
        # Under 22 CCR 50555.2(a), deduct premiums paid by and purchased
        # for any family member. Include both spouses' premiums and, when
        # they head their tax unit, their unmarried dependents' premiums.
        # Spouses filing separately share both tax units' dependent premiums.
        # Exclude another couple's dependents and dependents of a tax unit
        # where the couple are dependents.
        spouse = _ssi_spouse_index(person, period)
        safe_spouse = np.maximum(spouse, 0)
        unmarried_dependent = person("is_tax_unit_dependent", period) & (spouse < 0)
        dependents_premiums = where(
            person("is_tax_unit_head_or_spouse", period),
            person.tax_unit.sum(where(unmarried_dependent, own_premiums, 0)),
            0,
        )
        tax_unit_id = person.tax_unit.reference_entity.members_entity_id
        spouse_in_another_tax_unit = (spouse >= 0) & (
            tax_unit_id[safe_spouse] != tax_unit_id
        )
        family_dependents_premiums = dependents_premiums + where(
            spouse_in_another_tax_unit, dependents_premiums[safe_spouse], 0
        )
        premiums = where(
            couple_computation,
            _ssi_couple_total(person, period, own_premiums)
            + family_dependents_premiums,
            own_premiums,
        )
        deducts_premiums = p.deducts_health_insurance_premiums[state].astype(bool)
        # MC 176 (ACWDL 00-57) lines 16-17 subtract the additional disregard
        # and the premiums from income after the SSI exclusions.
        additional_disregard = where(
            couple_computation,
            p.additional_disregard.couple[state],
            p.additional_disregard.individual[state],
        )
        deductions = where(deducts_premiums, premiums, 0) + additional_disregard

        spousal_deemed = person(
            "medicaid_optional_senior_or_disabled_income_deemed_from_ineligible_spouse_monthly",
            period,
        )
        # SSI methodology (42 CFR 435.601) counts the applicant's own income
        # whether or not they meet SSI's noncitizen rules. People who are not
        # aged, blind, or disabled have no countable income here; a spouse's
        # income is deemed to the applicant instead.
        is_aged_blind_disabled = person("is_ssi_aged_blind_disabled", period)

        # ACWDL 20-24 Examples 2 and 5 combine the non-applicant spouse's
        # income with the applicant's income before the deductions, as
        # 20 CFR 416.1163(d)(2) does, so subtract the deductions from the
        # combined income and floor the result.
        countable = where(
            couple_computation,
            max_(personal_countable - deductions, 0) / 2,
            max_(personal_countable + spousal_deemed - deductions, 0),
        )
        # A reported SSI recipient can need an Illinois MANG(AABD) budget
        # for the buy-in test even without a separate SSI disability flag.
        if np.any(state == "IL"):
            is_aged_blind_disabled = is_aged_blind_disabled | (
                (state == "IL") & receives_ssi_for_209b_medicaid(person, period)
            )
        return where(is_aged_blind_disabled, countable, 0)


def _illinois_countable_income(person, period, parameters, couple_computation):
    # Illinois budgets MANG(AABD) income by its own rules (89 Ill. Adm. Code
    # 120). 120.330(a) counts all unearned income not specified as exempt, so
    # sources on SSI's list that AABD's list leaves out count too. Rent is
    # one of them (ssi_rental_income): 120.360(b) limits earned income to
    # wages and self-employment profits. A loss on one source is not income
    # and does not reduce another. In-kind income does not count: "Unearned
    # income in-kind shall be exempt" (120.340(b)). AABD's list includes SSI,
    # which 42 CFR 435.121(f)(1)(i) deducts.
    # NOTE: There is no input for actively managing a property, so a
    # self-employed landlord's rent also counts as unearned.
    gov = parameters(period).gov
    il_aabd = gov.states.il.dhs.aabd.income
    il_other_sources = [
        source
        for source in gov.ssa.ssi.income.sources.unearned
        if source not in il_aabd.sources.unearned
    ]
    # Section 120.330(c) drops cents from each unearned payment. Payment
    # frequencies are unknown, so assume one payment a month from each source.
    il_unearned = sum(
        np.floor(max_(add(person, period, [source]), 0))
        for source in [*il_aabd.sources.unearned, *il_other_sources]
        if source
        not in (
            "ssi",
            "farm_operations_income",
            "financial_assistance",
        )
    )
    # Section 120.335(a)(1) excludes outside contributions from the $25
    # exemption. Apply it once to other unearned income, then earnings.
    contributions = np.floor(max_(person("financial_assistance", period), 0))
    il_flat = il_aabd.exemption.flat
    il_flat_on_earnings = max_(il_flat - il_unearned, 0)
    # Schedule F profit is earned under 120.372. Farm rent stays unearned.
    il_earnings = max_(
        person("il_aabd_gross_earned_income", period) - person("rental_income", period),
        0,
    ) + max_(person("farm_operations_income", period), 0)
    # Section 120.370(a) allows payroll withholding and Social Security
    # tax. Assume one Illinois allowance on wages if withholding is unknown.
    # Federal withholding and other unreported employment expenses are
    # unavailable. Cash AABD's wage-based child care deduction is inapplicable.
    # Section 120.372(d) takes child care off profits, which is not modeled:
    # childcare_expenses is net of subsidies that depend on Medicaid.
    tax = gov.states.il.tax.income
    wages = person("employment_income", period)
    il_withholding = max_(wages - tax.exemption.personal / MONTHS_IN_YEAR, 0) * tax.rate
    withheld = annual_input(person, period, "il_withheld_income_tax")
    if withheld is not None:
        # Core stores zero for a person without an entry once another has one.
        entered = reported(person, "il_withheld_income_tax", period.this_year)
        il_withholding = where(
            entered | ~np.any(entered), withheld / MONTHS_IN_YEAR, il_withholding
        )
    # 120.362(b) exempts part of gross wages and net profits. These expenses
    # come out of wages, so none reduce profits before the exemption.
    il_remaining, il_expenses = apply_earnings_schedule(
        il_earnings,
        profits=0,
        expenses=person("employee_social_security_tax", period) + il_withholding,
        care=0,
        blind=person("is_blind", period.this_year),
        exemption=il_aabd.exemption,
    )
    il_own_countable = (
        contributions
        + max_(il_unearned - il_flat, 0)
        + max_(il_remaining - il_expenses - il_flat_on_earnings, 0)
    )
    return where(
        couple_computation,
        _ssi_couple_total(person, period, il_own_countable),
        il_own_countable,
    ) + person(
        "medicaid_optional_senior_or_disabled_unearned_income_deemed_from_ineligible_parent_monthly",
        period,
    )
