from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.medicare.savings_programs.income._msp_guidelines import (
    ma_msp_annual_limit,
    msp_guidelines,
)
from policyengine_us.variables.gov.hhs.medicare.savings_programs.income._msp_spouse_income import (
    msp_countable_amounts,
    msp_spouse_income,
    msp_spouses_are_individuals,
    msp_spouses_combine_income,
)
from policyengine_us.variables.gov.ssa.ssi.eligibility.resources.deemed._ssi_spouses import (
    _ssi_spouse_index,
)


class msp_tests_as_couple(Variable):
    value_type = bool
    entity = Person
    label = "Medicare Savings Program tests this person as a couple"
    definition_period = MONTH
    reference = (
        "https://www.law.cornell.edu/uscode/text/42/1396d#p",
        "https://www.mass.gov/doc/130-cmr-520000-masshealth-financial-eligibility-0/download#page=19",
        "https://www.law.cornell.edu/cfr/text/20/416.414",
        "https://www.law.cornell.edu/cfr/text/20/416.1160",
        "https://www.law.cornell.edu/cfr/text/20/416.1163",
        "https://www.law.cornell.edu/cfr/text/20/416.1801",
        "https://secure.ssa.gov/poms.nsf/lnx/0500501154",
        "https://secure.ssa.gov/poms.nsf/lnx/0501320400",
        "https://www.ecfr.gov/current/title-42/section-435.602#p-435.602(a)(2)(iii)",
        "https://www.medicaid.gov/sites/default/files/2019-12/medicaid-eligibilty-memo.pdf#page=2",
    )
    documentation = """
    Whether SSI's spouse rules count a spouse's income for this person, which also
    makes the two-person poverty guideline the income limit. That holds when both
    spouses are on Medicare, or when an ineligible spouse's income after allocations
    for ineligible children is more than the difference between the couple and
    individual benefit rates (20 CFR 416.1163(d)(2)). If it is not more, nothing is
    deemed (416.1163(d)(1)). A spouse who is eligible for SSI is not an ineligible
    spouse (416.1160(d)), so nothing is deemed from that spouse, and an eligible SSI
    couple with one spouse on Medicare is tested as two individuals, as CMS's
    family-size memorandum of October 2, 1997 describes. Deeming cannot leave a person
    better off than their own income would (416.1163(e)(2)), so a person whose own
    income against the one-person guideline is the stricter test is tested alone,
    which gives the less generous of the two tiers. A medical treatment facility
    that separates a couple also leaves each spouse tested alone (416.414(b)(3)),
    unless both are on Medicare, when the model still tests them together. Spouses
    whom a Pennsylvania care home separates are tested alone from the next month
    (pa_ssp_spouse_is_individual). A person with no co-resident spouse
    (_ssi_spouse_index) is always tested alone.
    Massachusetts compares the rounded monthly income standards for both
    budgets when rounding changes which budget gives the lower benefit.
    """

    def formula(person, period, parameters):
        year = period.this_year
        spouse = _ssi_spouse_index(person, year)
        spouse_earned, spouse_unearned = msp_spouse_income(
            person, period, parameters, spouse
        )
        p = parameters(period).gov.ssa.ssi.amount
        rate_difference = (p.couple - p.individual) * MONTHS_IN_YEAR
        spouse_income_is_deemed = spouse_earned + spouse_unearned > rate_difference
        split_by_facility = person("ssi_claim_is_joint", year) & ~person(
            "ssi_couple_computation_applies", period
        )
        # 20 CFR 416.1163(e)(2): "Your SSI benefit under the deeming rules cannot
        # be higher than it would be if deeming did not apply." Each tier is a
        # share of the poverty guideline, so the stricter test is the one with the
        # higher income relative to its guideline: own income against one person's,
        # or income with the spouse's deemed against two people's.
        own_countable, deemed_countable, _ = msp_countable_amounts(
            person, period, parameters, spouse
        )
        individual_fpg, couple_fpg = msp_guidelines(person, period, parameters)
        deemed_test_is_stricter = (
            deemed_countable * individual_fpg > own_countable * couple_fpg
        )
        # When one budget passes a rounded MassHealth ceiling and the other
        # fails, the income-to-guideline ratio can pick the wrong budget.
        # Retain the ratio as the tie-breaker when both give the same tier.
        limits = parameters(
            period
        ).gov.hhs.medicare.savings_programs.eligibility.income.state_fpl_limit
        in_ma = person.household("state_code", period) == StateCode.MA
        if limits.qmb.MA and np.any(in_ma & spouse_income_is_deemed):
            own = np.round(own_countable.astype(float), 2)
            deemed = np.round(deemed_countable.astype(float), 2)
            for rate in (limits.qmb.MA, limits.slmb.MA, limits.qi.MA):
                own_passes = own <= ma_msp_annual_limit(individual_fpg, rate)
                deemed_passes = deemed <= ma_msp_annual_limit(couple_fpg, rate)
                deemed_test_is_stricter = where(
                    in_ma & (own_passes != deemed_passes),
                    own_passes,
                    deemed_test_is_stricter,
                )
        apart = split_by_facility | msp_spouses_are_individuals(person, period, spouse)
        return msp_spouses_combine_income(person, period, spouse) | (
            spouse_income_is_deemed & ~apart & deemed_test_is_stricter
        )
