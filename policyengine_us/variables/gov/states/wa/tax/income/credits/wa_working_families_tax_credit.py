from policyengine_us.model_api import *
from policyengine_us.tools.tin_inputs import has_taxpayer_number
from policyengine_us.tools.state_eitc_helpers import (
    calculate_eitc_demographic_eligibility,
    eitc_filing_requirement_met,
    eitc_filing_status_eligible,
    eitc_section_911_eligible,
)


class wa_working_families_tax_credit(Variable):
    value_type = float
    entity = TaxUnit
    label = "Washington Working Families Tax Credit"
    unit = USD
    definition_period = YEAR
    reference = (
        "https://app.leg.wa.gov/RCW/default.aspx?cite=82.08.0206",
        "https://uscode.house.gov/us/usc/t26/s32/#c-1-A",
        "https://www.irs.gov/pub/irs-prior/p596--2025.pdf#page=18",
        "https://uscode.house.gov/us/usc/t26/s32/#c-1-B",
        "https://lawfilesext.leg.wa.gov/biennium/2025-26/Pdf/Bills/Senate%20Passed%20Legislature/6346-S.PL.pdf#page=61",
        # The (3)(c) $50 minimum-credit floor and the (3)(f) rate-setting rule
        # are on the next page.
        "https://lawfilesext.leg.wa.gov/biennium/2025-26/Pdf/Bills/Senate%20Passed%20Legislature/6346-S.PL.pdf#page=62",
        # WAC 458-20-285 implements the WFTC and publishes the per-dollar
        # reduction rates; DOR's Excise Tax Advisory ETA 3240 lists the
        # per-year, per-child-count rates and the nearest-dollar rounding rule.
        "https://apps.leg.wa.gov/wac/default.aspx?cite=458-20-285",
        "https://dor.wa.gov/sites/default/files/2026-07/ETA3240.2026.pdf",
        # IRC 152(c)(3)(B), included in the federal EITC rules as in effect on
        # June 9, 2022, waives the qualifying-child age test for permanently
        # and totally disabled individuals.
        "https://www.law.cornell.edu/uscode/text/26/152#c_3_B",
    )
    defined_for = StateCode.WA

    def formula(tax_unit, period, parameters):
        p = parameters(
            period
        ).gov.states.wa.tax.income.credits.working_families_tax_credit
        # RCW 82.08.0206(2)(d) pins Washington's WFTC to the federal EITC
        # rules as in effect on June 9, 2022. The snapshot date is a
        # statutory literal; policyengine-core parameters do not support
        # date-valued types, so the date appears here rather than in the
        # parameter tree.
        frozen_eitc = parameters.gov.irs.credits.eitc("2022-06-09")
        # The June 9, 2022 Internal Revenue Code still contains the EITC
        # inflation-adjustment provisions (26 U.S.C. 32(j)), so the
        # inflation-indexed dollar amounts (the investment-income limit here,
        # and the maximum qualifying income) track the current tax year, while
        # the structural rules (age band, disabled-dependent waiver,
        # separate-filer rule) stay on the frozen snapshot. Washington DOR
        # publishes the current-year federal investment-income limit each year.
        # The indexed amounts come from Washington's own parameters, so a later
        # change to the federal credit does not move them.
        person = tax_unit.members
        has_tin = has_taxpayer_number(person, period)
        is_head_or_spouse = person("is_tax_unit_head_or_spouse", period)
        # The IRC 152(c) qualifying-child definition, including the
        # 152(c)(3)(B) disabled age waiver and the 152(c)(2) relationship test
        # (both part of the frozen 2022-06-09 federal EITC rules), matching
        # the federal eitc_child_count.
        child_count = tax_unit.sum(person("is_eitc_qualifying_child", period) & has_tin)
        filer_has_tin = tax_unit.sum(is_head_or_spouse & ~has_tin) == 0
        federal_identification_eligible = tax_unit(
            "filer_meets_eitc_identification_requirements", period
        )
        filing_status = tax_unit("filing_status", period)
        separate = filing_status == filing_status.possible_values.SEPARATE
        federal_child_count = tax_unit("eitc_child_count", period)
        # RCW 82.08.0206(2)(f) also counts qualifying children with ITINs.
        # Use the larger count for both eligibility and the credit amount.
        wftc_child_count = max_(federal_child_count, child_count)
        age = person("age", period)
        student = person("is_full_time_student", period)
        min_age = frozen_eitc.eligibility.age.min
        min_age_student = frozen_eitc.eligibility.age.min_student
        max_age = frozen_eitc.eligibility.age.max
        age_floor = where(student, min_age_student, min_age)
        # Under IRC 32(c)(1)(A)(ii)(II)-(III) and IRS Publication 596, a
        # childless couple needs one spouse in the age range in completed
        # years, and neither spouse can be another taxpayer's dependent.
        meets_age_test = tax_unit.any(
            is_head_or_spouse & (age >= age_floor) & (np.floor(age) <= max_age)
        )
        dependent_elsewhere = tax_unit(
            "head_or_spouse_is_dependent_elsewhere_without_filing_exception", period
        )
        demographic_eligible = (wftc_child_count > 0) | (
            meets_age_test & ~dependent_elsewhere
        )
        federal_demographic_eligible = calculate_eitc_demographic_eligibility(
            tax_unit, period, frozen_eitc, federal_child_count
        )
        investment_income_eligible = (
            tax_unit("eitc_relevant_investment_income", period)
            <= p.federal_eitc.phase_out.max_investment_income
        )
        # RCW 82.08.0206(2)(b): income is earned income under 26 U.S.C. 32,
        # both spouses combined on a joint return, net of a self-employment
        # loss.
        earnings = tax_unit("eitc_earned_income", period)
        maximum_qualifying_income = tax_unit(
            "wa_working_families_tax_credit_maximum_qualifying_income", period
        )
        is_filer = eitc_filing_requirement_met(tax_unit, period)
        takes_up_eitc = tax_unit("takes_up_eitc", period)
        # WAC 458-20-285 Answer 4C applies through tax year 2027. From 2028,
        # RCW 82.08.0206(2)(a)(ii)(C) and (2)(b) cap earned income alone.
        if p.maximum_qualifying_income.in_effect:
            income_eligible = (earnings > 0) & (earnings <= maximum_qualifying_income)
        else:
            agi = tax_unit("adjusted_gross_income", period)
            income_eligible = (earnings > 0) & (
                max_(earnings, agi) < maximum_qualifying_income
            )

        filing_status_eligible = eitc_filing_status_eligible(
            tax_unit, period, parameters, frozen_eitc.eligibility.separate_filer
        )
        if not p.waives_separated_spouse_rule:
            filing_status_eligible &= ~tax_unit(
                "eitc_childless_filer_with_spouse_on_another_return", period
            )
        eitc_eligible = (
            income_eligible
            & federal_demographic_eligible
            & federal_identification_eligible
            & investment_income_eligible
            & filing_status_eligible
            & is_filer
            & takes_up_eitc
        )
        needs_state_only_path = (
            (~federal_identification_eligible & filer_has_tin)
            | separate
            | (child_count > federal_child_count)
        )
        # WAC 458-20-285(1)(c)(ii) and Answer 1A waive the federal
        # separated-spouse rule from tax year 2023 for separate returns only.
        # A separated head of household still has to meet it.
        state_filing_status_eligible = filing_status_eligible | (
            separate & p.waives_separated_spouse_rule
        )
        state_only_eitc_eligible = needs_state_only_path & (
            income_eligible
            & demographic_eligible
            & filer_has_tin
            & investment_income_eligible
            & state_filing_status_eligible
            & is_filer
            & takes_up_eitc
        )

        # ESSB 6346 Sec. 901: age expansion eligibility (effective 2028)
        age_expansion_eligible = tax_unit(
            "wa_working_families_tax_credit_age_expansion_eligible", period
        )

        # IRC 32(c)(1)(B): another taxpayer's qualifying child can't claim
        # the credit, even with a qualifying child of their own. This applies
        # on every route.
        qualifying_child_elsewhere = tax_unit(
            "head_or_spouse_is_qualifying_child_of_another_taxpayer", period
        )
        eligible = (
            (eitc_eligible | state_only_eitc_eligible | age_expansion_eligible)
            & eitc_section_911_eligible(tax_unit, period)
            & ~qualifying_child_elsewhere
        )

        max_amount = p.amount.calc(wftc_child_count)
        # WFTC phases out at a certain amount below maximum qualifying income.
        # Before ESSB 6346, this is the frozen federal EITC maximum AGI.
        # From 2028 onward, it is the greater of that amount and the cash
        # assistance need standard for the tax household size.
        phase_out_start_reduction = p.phase_out.start_below_eitc.calc(wftc_child_count)
        phase_out_start = maximum_qualifying_income - phase_out_start_reduction
        # RCW 82.08.0206(3)(f) delegates the per-dollar reduction rate to DOR,
        # which sets it (via ETA 3240) at (maximum amount / phase-out band) so
        # the credit reaches the $50 statutory minimum at the maximum
        # qualifying income. WAC 458-20-285 Answer 10D publishes the resulting
        # 2022-base per-dollar rates ($0.12 for 0-1 children, $0.18 for 2,
        # $0.24 for 3+), which equal this ratio. The $50 minimum (RCW
        # 82.08.0206(3)(c)) then floors any positive reduced amount.
        phase_out_rate = max_amount / phase_out_start_reduction
        # The reduction is measured on earned income: RCW 82.08.0206(3)(b)
        # reduces the refund "per additional dollar of income", and (2)(b)
        # defines "income" as earned income under 26 U.S.C. Sec. 32. WAC
        # 458-20-285 Answer 10C: "The department calculates your WFTC refund
        # based on your earned income".
        excess = max_(0, earnings - phase_out_start)
        reduction = excess * phase_out_rate
        phased_out_amount = max_amount - reduction
        # RCW 82.08.0206(3)(b): the reduced refund is rounded to the nearest
        # dollar. The $50 statutory minimum (RCW 82.08.0206(3)(c)) gates on the
        # UNROUNDED amount, so a positive amount that rounds toward zero still
        # floors to $50 rather than dropping to $0. This also makes the floor
        # residue-proof against float error exactly at the ceiling
        # (Sec. 901(2)(a)(ii)(C)).
        amount_if_eligible = where(
            phased_out_amount > 0,
            max_(p.min_amount, round_(phased_out_amount)),
            0,
        )
        return amount_if_eligible * eligible
