from policyengine_us.model_api import *


class nj_eitc_income_eligible(Variable):
    value_type = bool
    entity = TaxUnit
    label = "New Jersey Eligible for EITC"
    definition_period = YEAR
    reference = (
        "https://pub.njleg.gov/bills/2020/PL21/130_.PDF#page=2",
        "https://www.govinfo.gov/content/pkg/USCODE-2023-title26/pdf/USCODE-2023-title26-subtitleA-chap1-subchapA-partIV-subpartC-sec32.pdf#page=3",
        "https://www.irs.gov/pub/irs-prior/p596--2025.pdf#page=32",
    )
    defined_for = StateCode.NJ

    def formula(tax_unit, period, parameters):
        # N.J.S.A. 54A:4-7a.(4) requires filers on the age-expanded path to
        # "meet all qualifications, except for the minimum or maximum age,
        # for the federal earned income tax credit". That includes the
        # federal investment income test, so reuse the federal
        # disqualified-income measure (Pub 596 Worksheet 1 baskets) rather
        # than a separate sum that lets rental or passive losses offset
        # interest and dividends.
        p = parameters(period).gov
        investment_eligible = tax_unit("eitc_investment_income_eligible", period)
        is_joint = tax_unit("tax_unit_is_joint", period)
        federal = p.irs.credits.eitc
        rate = federal.phase_out.rate.calc(0)
        table_limits = (
            p.states.nj.tax.income.credits.eitc.eligibility.table_phaseout_end
        )
        if np.isinf(table_limits.calc(0)):
            # Project the limit from the federal schedule when no IRS limit
            # is available.
            start = federal.phase_out.start.calc(0)
            joint_bonus = federal.phase_out.joint_bonus.calc(0)
            phaseout_end = start + is_joint * joint_bonus + federal.max.calc(0) / rate
        else:
            phaseout_end = table_limits.calc(is_joint.astype(int))

        # The childless table phases out using the greater of earnings and
        # AGI. Its last $50 band is shortened at the IRS income limit.
        # Evaluate the band midpoint to test for at least $1 after rounding
        # (IRS Publication 596, EIC Table).
        income = max_(
            tax_unit("adjusted_gross_income", period),
            tax_unit("eitc_earned_income", period),
        )
        band_start = np.floor(income / 50) * 50
        band_end = min_(band_start + 50, phaseout_end)
        midpoint = (band_start + band_end) / 2
        credit_rounds_up = (phaseout_end - midpoint) * rate >= 0.5
        return investment_eligible & (income < phaseout_end) & credit_rounds_up
