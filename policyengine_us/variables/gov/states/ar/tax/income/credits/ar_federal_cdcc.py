from policyengine_us.model_api import *
from policyengine_us.variables.gov.irs.credits.cdcc.min_head_spouse_earned import (
    lesser_head_spouse_earned,
)
from policyengine_us.variables.gov.irs.income.adjusted_earnings import (
    earnings_before_zero_floor,
)
from policyengine_us.variables.gov.states.ar.tax.income.ar_taxable_dependent_care_benefits import (
    ar_earned_before_zero_floor,
    ar_lesser_head_spouse_earned,
)


class ar_federal_cdcc(Variable):
    value_type = float
    entity = TaxUnit
    label = "Federal Child and Dependent Care Credit replicated to include Arkansas limitations"
    unit = USD
    definition_period = YEAR
    reference = (
        "https://codes.findlaw.com/ar/title-26-taxation/ar-code-sect-26-51-502/",
        "https://www.dfa.arkansas.gov/wp-content/uploads/2021_AR2441_Child_andDependentCareExpenses.pdf#page=1",
        "https://www.dfa.arkansas.gov/wp-content/uploads/2021_AR2441_Child_andDependentCareExpenses_Instructions.pdf#page=1",
        "https://www.law.cornell.edu/cfr/text/26/1.21-2",
    )
    defined_for = StateCode.AR

    def formula(tax_unit, period, parameters):
        # Ark. Code Ann. § 26-51-502(b)(1) adopts IRC § 21 as in effect on
        # January 2, 2013, a static-conformity snapshot that governs every
        # year the credit applies to. We pin the federal CDCC parameters to
        # the 2020 instant, whose values are identical to the January 2, 2013
        # law ($3,000/$6,000 caps, 35-to-20 percent rate, no second phase-out)
        # and predate both ARPA's 2021 expansion and the scheduled 2026
        # federal change, neither of which a static-conformity state adopts.
        # Same pinning pattern as va_child_dependent_care_deduction_cdcc_limit
        # and id_cdcc_limit.
        p = parameters("2020-01-01").gov.irs.credits.cdcc

        person = tax_unit.members
        sim = tax_unit.simulation
        filing_status = tax_unit("filing_status", period)
        statuses = filing_status.possible_values
        is_head = person("is_tax_unit_head", period)
        is_spouse = person("is_tax_unit_spouse", period)
        head_or_spouse = person("is_tax_unit_head_or_spouse", period)
        has_spouse = tax_unit.any(is_spouse)

        # AR2441 instructions allow Arkansas Status 1, 2, 3, 4, and 6; a
        # two-spouse tax unit files Status 2 or 4 even when federal
        # filing_status is SEPARATE.
        eligible = tax_unit("cdcc_filing_status_eligible", period) | (
            has_spouse & (filing_status == statuses.SEPARATE)
        )
        # AR2441 lines 2-3 & IRC § 21(c) / § 26-51-404(b)(12)(B):
        # exclude care expenses paid with filers' employer-provided
        # dependent-care benefits excluded under Arkansas § 129 conformity,
        # and reduce the $3,000/$6,000 dollar limit dollar-for-dollar by that
        # exclusion. Dependents' own employer benefits are excluded.
        filer_benefits = where(
            head_or_spouse,
            person("dependent_care_employer_benefits", period),
            0,
        )
        ar_taxable_dep_care = where(
            head_or_spouse,
            person("ar_taxable_dependent_care_benefits", period),
            0,
        )
        ar_dep_care_exclusion = max_(
            tax_unit.sum(filer_benefits) - tax_unit.sum(ar_taxable_dep_care),
            0,
        )
        childcare = tax_unit("cdcc_qualifying_childcare_expenses", period)
        adult_care = add(tax_unit, period, ["care_expenses"])
        expenses = max_(childcare + adult_care - ar_dep_care_exclusion, 0)
        count_eligible = min_(
            p.eligibility.max, tax_unit("count_cdcc_eligible", period)
        )
        dollar_limit = max_(p.max * count_eligible - ar_dep_care_exclusion, 0)
        capped_expenses = min_(expenses, dollar_limit)

        # AR2441 lines 4-5 & 26 CFR § 1.21-2(b)(3): earned income for the
        # credit includes taxable dependent-care benefits (line 25 / 1040 line
        # 1e), waived active-duty military compensation taxed by Arkansas, and
        # active farm/partnership SE earnings in addition to Box 1 wages and
        # Schedule C earnings.
        excluded_mw = person("excluded_medicaid_waiver_payments", period)
        on_line_1z = person(
            "elects_medicaid_waiver_payments_in_earned_income", period
        ) | person("elects_medicaid_waiver_payments_in_actc_earned_income", period)
        waived_mil_pay = where(
            person("ar_claims_military_service_income_exemption", period),
            0,
            max_(person("military_service_income", period), 0),
        )
        fed_taxable_wages = (
            person("irs_employment_income", period) - excluded_mw * ~on_line_1z
        )
        ar_taxable_wages = fed_taxable_wages + ar_taxable_dep_care + waived_mil_pay
        fed_base_earned = max_(
            0,
            earnings_before_zero_floor(person, period, parameters, fed_taxable_wages),
        )
        fed_calc_head = tax_unit.sum(is_head * fed_base_earned)
        fed_calc_spouse = tax_unit.sum(is_spouse * fed_base_earned)
        ar_raw_credit_earnings = ar_earned_before_zero_floor(
            person, period, parameters, ar_taxable_wages
        )
        ar_credit_earnings = max_(0, ar_raw_credit_earnings)
        calc_head_earned = tax_unit.sum(is_head * ar_credit_earnings)
        calc_spouse_earned = tax_unit.sum(is_spouse * ar_credit_earnings)
        calc_earned_limit = ar_lesser_head_spouse_earned(
            tax_unit, period, parameters, calc_head_earned, calc_spouse_earned
        )

        adj_supplied = has_input_for_period(sim, "adjusted_earnings", period)
        head_supplied = has_input_for_period(sim, "head_earned", period)
        spouse_supplied = has_input_for_period(sim, "spouse_earned", period)
        min_supplied = has_input_for_period(sim, "min_head_spouse_earned", period)

        if min_supplied:
            supplied_min = tax_unit("min_head_spouse_earned", period)
            fed_calc_min = lesser_head_spouse_earned(
                tax_unit, period, parameters, fed_calc_head, fed_calc_spouse
            )
            earned_limit = max_(calc_earned_limit + (supplied_min - fed_calc_min), 0)
        elif head_supplied or spouse_supplied or adj_supplied:
            ar_head_raw = tax_unit.sum(is_head * ar_raw_credit_earnings)
            ar_spouse_raw = tax_unit.sum(is_spouse * ar_raw_credit_earnings)
            head_earned = (
                max_(0, ar_head_raw + (tax_unit("head_earned", period) - fed_calc_head))
                if (head_supplied or adj_supplied)
                else calc_head_earned
            )
            spouse_earned = (
                max_(
                    0,
                    ar_spouse_raw
                    + (tax_unit("spouse_earned", period) - fed_calc_spouse),
                )
                if (spouse_supplied or adj_supplied)
                else calc_spouse_earned
            )
            earned_limit = ar_lesser_head_spouse_earned(
                tax_unit, period, parameters, head_earned, spouse_earned
            )
        else:
            earned_limit = calc_earned_limit

        # AR2441 lines 4-6: cap at the lower of head and spouse earnings.
        relevant_expenses = min_(capped_expenses, earned_limit)
        # AR2441 lines 7-8: the rate phases from 35 to 20 percent of the
        # smallest amount as adjusted gross income rises; the 2013-law
        # schedule has no second phase-out.
        agi = tax_unit("adjusted_gross_income", period)
        excess_agi = max_(0, agi - p.phase_out.start)
        increments = np.ceil(excess_agi / p.phase_out.increment)
        rate = max_(p.phase_out.min, p.phase_out.max - increments * p.phase_out.rate)
        return eligible * relevant_expenses * rate
