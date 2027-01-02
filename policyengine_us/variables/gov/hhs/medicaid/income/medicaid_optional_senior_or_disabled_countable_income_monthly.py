from policyengine_us.model_api import *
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
        "https://www.law.cornell.edu/regulations/california/22-CCR-50030",
        "https://www.law.cornell.edu/regulations/california/22-CCR-50041",
        "https://www.law.cornell.edu/uscode/text/42/1395r#i",
        "https://www.law.cornell.edu/cfr/text/20/416.1163",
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
        # The family is the children under 21 and their parents (22 CCR
        # 50030, 50041), so an individual budget counts no other dependent,
        # such as the applicant's own parent. A couple's budget still counts
        # every unmarried dependent.
        spouse = _ssi_spouse_index(person, period)
        safe_spouse = np.maximum(spouse, 0)
        unmarried_dependent = person("is_tax_unit_dependent", period) & (spouse < 0)
        tax_unit_id = person.tax_unit.reference_entity.members_entity_id
        spouse_in_another_tax_unit = (spouse >= 0) & (
            tax_unit_id[safe_spouse] != tax_unit_id
        )

        def dependents_total(counted):
            own = where(
                person("is_tax_unit_head_or_spouse", period),
                person.tax_unit.sum(where(counted, own_premiums, 0)),
                0,
            )
            return own + where(spouse_in_another_tax_unit, own[safe_spouse], 0)

        age_limit = parameters(
            period
        ).gov.hhs.medicaid.eligibility.categories.medically_needy.categories.child.age_limit
        child = person("age", period.this_year) < age_limit[state]
        premiums = where(
            couple_computation,
            _ssi_couple_total(person, period, own_premiums)
            + dependents_total(unmarried_dependent),
            own_premiums
            + where(state == "CA", dependents_total(unmarried_dependent & child), 0),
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
        return where(is_aged_blind_disabled, countable, 0)
