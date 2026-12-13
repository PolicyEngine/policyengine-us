from policyengine_us.model_api import *


class is_aca_marketplace_enrollee(Variable):
    value_type = bool
    entity = Person
    label = "Person is enrolled in Marketplace coverage"
    definition_period = YEAR
    reference = (
        "https://www.law.cornell.edu/cfr/text/45/155.305#a",
        "https://www.law.cornell.edu/uscode/text/26/36B#c_1",
        # The credit's plans are those enrolled in through an Exchange
        # established by a State (36B(c)(2)(A)); "State" means the 50 States
        # and the District of Columbia (42 U.S.C. 18024(d)).
        "https://www.law.cornell.edu/uscode/text/26/36B#c_2_A",
        "https://www.law.cornell.edu/uscode/text/42/18024#d",
    )
    documentation = (
        "Whether a person meets the model's Marketplace enrollment conditions. "
        "These include the TIN, immigration-status, other-minimum-essential-"
        "coverage and Medicaid coverage-gap conditions of pays_aca_premium, "
        "without its premium condition, outside Puerto Rico, Guam and the "
        "Virgin Islands, which have no Exchange. A supplied pays_aca_premium "
        "of true still marks an enrollee there, as it does for every other "
        "condition. The credit stays 0 because the territories' infinite "
        "income fraction fails the income test. A child beyond the three "
        "oldest counts as an enrollee without an age-rated premium "
        "(45 CFR 147.102(c)(1)). pays_aca_premium is this "
        "variable restricted to those who pay one. So a supplied "
        "pays_aca_premium of true also marks an enrollee. This flag applies "
        "regardless of Marketplace take-up. The tax unit's modeled enrollment "
        "(enrolls_in_aca_marketplace) applies take-up and gates the calculated "
        "selected-plan premium used by used_aca_ptc."
    )

    def formula(person, period, parameters):
        if has_input_for_period(person.simulation, "pays_aca_premium", period):
            supplied_pays = person("pays_aca_premium", period)
            if period.start.year == 2014 or supplied_pays.all():
                return supplied_pays
        immigration_eligible = person("is_aca_ptc_immigration_status_eligible", period)
        taxpayer_has_tin = person.tax_unit("taxpayer_has_tin", period)
        is_status_eligible = taxpayer_has_tin & immigration_eligible

        p = parameters(period).gov.aca
        is_coverage_eligible = add(person, period, p.ineligible_coverage) == 0

        # The Medicaid coverage gap: under the premium tax credit's income
        # floor, income-ineligible under the eligibility scale itself, with no
        # Medicaid pathway (already required by ineligible_coverage above: a
        # non-expansion state, or a status bar), and without the below-poverty
        # exception for lawfully present immigrants, which 26 U.S.C.
        # 36B(c)(1)(B) carried until P.L. 119-21 repealed it from 2026. The
        # scale's own result is read, not just its threshold, so a reform that
        # makes the first bracket income-eligible reopens the credit here
        # instead of being blocked by a threshold that did not move. The model
        # assumes nobody in that gap buys the full-price benchmark plan;
        # charging it made a Wyoming adult at $0 of income pay $11,769 a year
        # (policyengine-us #9472). Only the floor is gated: above the
        # eligibility ceiling, where the 2026 subsidy cliff returns, full
        # price is what an enrollee pays.
        income_eligibility = p.ptc_income_eligibility
        magi_frac = person.tax_unit("aca_magi_fraction", period)
        floor = income_eligibility.thresholds[1]
        below_fpl_exception = person.tax_unit(
            "aca_ptc_below_fpl_immigration_exception", period
        )
        in_coverage_gap = (
            (magi_frac < floor)
            & ~income_eligibility.calc(magi_frac)
            & ~below_fpl_exception
        )

        # Puerto Rico, Guam and the Virgin Islands have no Exchange: 36B(c)(2)(A)
        # counts plans enrolled in through an Exchange established by a State,
        # and 42 U.S.C. 18024(d) defines a State as the 50 States and the
        # District of Columbia. So nobody in them enrolls in a Marketplace
        # plan.
        state_group = person.household("state_group", period)
        groups = state_group.possible_values
        has_exchange = (
            (state_group != groups.GU)
            & (state_group != groups.PR)
            & (state_group != groups.VI)
        )

        enrolled = (
            is_status_eligible & is_coverage_eligible & ~in_coverage_gap & has_exchange
        )
        # Everyone who pays an age-rated premium is an enrollee, so a supplied
        # pays_aca_premium of true marks one. The formula of pays_aca_premium
        # reads this variable, so only a supplied value is read.
        if has_input_for_period(person.simulation, "pays_aca_premium", period):
            enrolled = enrolled | person("pays_aca_premium", period)
        return enrolled
