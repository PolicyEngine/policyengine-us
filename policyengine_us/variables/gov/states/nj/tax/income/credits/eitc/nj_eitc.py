from policyengine_us.model_api import *
from policyengine_us.tools.state_eitc_helpers import eitc_filing_requirement_met


class nj_eitc(Variable):
    value_type = float
    entity = TaxUnit
    label = "New Jersey EITC"
    unit = USD
    definition_period = YEAR
    reference = (
        # P.L. 2021, c.130, section 1a(1) and (4).
        "https://pub.njleg.state.nj.us/Bills/2020/PL21/130_.HTM",
        # 2025 NJ-1040 instructions, line 58.
        "https://www.nj.gov/treasury/taxation/pdf/other_forms/tgi-ee/2025/1040i.pdf#page=44",
    )
    defined_for = StateCode.NJ

    def formula(tax_unit, period, parameters):
        # Get parameter tree for NJ EITC.
        p = parameters(period).gov.states.nj.tax.income.credits.eitc
        # Get parameter tree for federal EITC.
        p_fed = parameters(period).gov.irs.credits.eitc

        # Section 1a(1) matches the federal credit. Section 1a(3) also
        # requires married filers to file jointly, subject to NJ's exceptions.
        federal_eitc_eligible = tax_unit("eitc_eligible", period) & tax_unit(
            "nj_eitc_separate_filer_eligible", period
        )

        # Section 1a(1) bases the match on the amount that would be allowed.
        # For a claimant with a supplied federal credit of zero, compute
        # the allowable amount on the federal schedule.
        phased_in = tax_unit("eitc_phased_in", period)
        maximum = tax_unit("eitc_maximum", period)
        reduction = tax_unit("eitc_reduction", period)
        allowable = min_(phased_in, max_(0, maximum - reduction))
        paid = tax_unit("eitc", period)
        regular_amount = where(paid > 0, paid, allowable)

        # Section 1a(4) matches the federal childless maximum. The income
        # gate checks the upper table limit, and the first table band starts
        # at $1 of earned income. The phase-in rate is the credit at $1.
        phase_in_rate = tax_unit("eitc_phase_in_rate", period)
        age_path_eligible = tax_unit("nj_childless_eitc_age_eligible", period) & (
            phased_in >= phase_in_rate
        )
        federal_amount = select(
            [federal_eitc_eligible, age_path_eligible],
            [regular_amount, p_fed.max.calc(0)],
            default=0,
        )
        # us-nj:eitc-match-follows-take-up: a household that does not take
        # up the federal EITC does not claim New Jersey's either. Both
        # routes also require the same filing condition as the federal EITC.
        claims = tax_unit("takes_up_eitc", period) & eitc_filing_requirement_met(
            tax_unit, period
        )
        return federal_amount * p.match * claims
