from policyengine_us.model_api import *
from policyengine_us.tools.tin_inputs import has_taxpayer_number
from policyengine_us.tools.state_eitc_helpers import (
    eitc_filing_requirement_met,
    eitc_filing_status_eligible,
    eitc_section_911_eligible,
)


class wa_working_families_tax_credit_age_expansion_eligible(Variable):
    value_type = bool
    entity = TaxUnit
    label = "Eligible for Washington Working Families Tax Credit via age expansion"
    definition_period = YEAR
    reference = (
        "https://lawfilesext.leg.wa.gov/biennium/2025-26/Pdf/Bills/Senate%20Passed%20Legislature/6346-S.PL.pdf#page=60",
        "https://uscode.house.gov/us/usc/t26/s32/#c-1-A",
        "https://www.irs.gov/pub/irs-prior/p596--2025.pdf#page=18",
        "https://uscode.house.gov/us/usc/t26/s32/#c-1-B",
    )
    defined_for = StateCode.WA

    def formula(tax_unit, period, parameters):
        # ESSB 6346 Sec. 901(2)(a)(ii)(D): individuals who would otherwise
        # qualify for EITC except for age can qualify if at least age 18.
        #
        # Methodology note (age): Sec. 901(2)(a)(ii)(D) refers to age as of the
        # prior tax year. PolicyEngine evaluates a single period, so this
        # formula uses current-period age_head / age_spouse as an approximation.
        # The off-by-one-year edge case (filer turning min_age during the tax
        # year) is not modeled.
        wftc = parameters(
            period
        ).gov.states.wa.tax.income.credits.working_families_tax_credit
        p = wftc.age_expansion

        expansion_in_effect = p.in_effect
        person = tax_unit.members
        age_head = tax_unit("age_head", period)
        age_spouse = tax_unit("age_spouse", period)
        filer_meets_min_age = (age_head >= p.min_age) | (age_spouse >= p.min_age)
        is_head_or_spouse = person("is_tax_unit_head_or_spouse", period)
        has_tin = has_taxpayer_number(person, period)
        filers_have_tin = tax_unit.sum(is_head_or_spouse & ~has_tin) == 0
        # ESSB 6346 Sec. 901(2)(a)(ii)(D) relaxes the age test. Without a
        # qualifying child with a TIN, neither filer can be another taxpayer's
        # dependent under IRC 32(c)(1)(A)(ii)(III) and IRS Publication 596.
        has_child = (tax_unit("eitc_child_count", period) > 0) | tax_unit.any(
            person("is_eitc_qualifying_child", period) & has_tin
        )
        dependent_elsewhere = tax_unit(
            "head_or_spouse_is_dependent_elsewhere_without_filing_exception", period
        )
        # IRC 32(c)(1)(B): another taxpayer's qualifying child can't claim
        # the credit, even with a qualifying child of their own.
        qualifying_child_elsewhere = tax_unit(
            "head_or_spouse_is_qualifying_child_of_another_taxpayer", period
        )
        # RCW 82.08.0206(2)(d) pins WFTC to the federal EITC rules as in
        # effect on June 9, 2022; this snapshot date is a statutory literal.
        # The investment-income limit is an inflation-indexed dollar amount
        # (26 U.S.C. 32(j), inside the pinned June 9, 2022 Code), so it tracks
        # the current tax year -- matching Washington DOR's published limits --
        # even though the WFTC's structural rules stay on the frozen snapshot.
        # It comes from Washington's own parameters, so a later change to the
        # federal credit does not move it.
        investment_income_eligible = (
            tax_unit("eitc_relevant_investment_income", period)
            <= wftc.federal_eitc.phase_out.max_investment_income
        )
        # RCW 82.08.0206(2)(b) earned income, as in wa_working_families_tax_credit.
        earnings = tax_unit("eitc_earned_income", period)
        agi = tax_unit("adjusted_gross_income", period)
        # ESSB 6346 Sec. 901(2)(a)(ii)(C) makes the age-expansion path eligible
        # when income is "equal to or less than" the maximum qualifying income,
        # so this ceiling test is inclusive (`<=`) -- unlike the main
        # wa_working_families_tax_credit variable, whose pre-2028 baseline path
        # uses the strict `<` of WAC 458-20-285(4) / Answer 4C.
        income_eligible = (earnings > 0) & (
            max_(earnings, agi)
            <= tax_unit(
                "wa_working_families_tax_credit_maximum_qualifying_income", period
            )
        )
        # WAC 458-20-285(1)(c)(ii) waives the federal separated-spouse rule for
        # separate returns only. A separated head of household still has to
        # meet it.
        filing_status = tax_unit("filing_status", period)
        separate = filing_status == filing_status.possible_values.SEPARATE
        frozen_eitc = parameters.gov.irs.credits.eitc("2022-06-09")
        filing_status_eligible = eitc_filing_status_eligible(
            tax_unit, period, parameters, frozen_eitc.eligibility.separate_filer
        ) | (separate & wftc.waives_separated_spouse_rule)
        is_filer = eitc_filing_requirement_met(tax_unit, period)
        takes_up_eitc = tax_unit("takes_up_eitc", period)

        return (
            expansion_in_effect
            & filer_meets_min_age
            & (has_child | ~dependent_elsewhere)
            & ~qualifying_child_elsewhere
            & income_eligible
            & investment_income_eligible
            & filers_have_tin
            & filing_status_eligible
            & eitc_section_911_eligible(tax_unit, period)
            & is_filer
            & takes_up_eitc
        )
