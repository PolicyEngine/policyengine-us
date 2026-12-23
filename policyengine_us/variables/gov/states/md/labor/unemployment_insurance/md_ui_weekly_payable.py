from policyengine_us.model_api import *


class md_ui_weekly_payable(Variable):
    """Weekly payment including any available dependent allowance."""

    value_type = float
    entity = Person
    label = "Maryland UI weekly payable amount"
    unit = USD
    definition_period = YEAR
    defined_for = "md_ui_monetarily_eligible"
    reference = (
        "https://mgaleg.maryland.gov/2026RS/Statute_Web/gle/8-801.pdf#page=1",
        "https://mgaleg.maryland.gov/2026RS/Statute_Web/gle/8-803.pdf#page=19",
        "https://regs.maryland.gov/us/md/exec/comar/09.32.02.09",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.states.md.labor.unemployment_insurance.partial
        weekly_benefit = person("md_ui_weekly_benefit_amount", period)
        allowance = person("md_ui_dependent_allowance", period)
        total_weekly_benefit = weekly_benefit + allowance
        gross_earnings = person("md_ui_gross_weekly_earnings", period)
        election_judge_earnings = person("md_ui_election_judge_weekly_earnings", period)

        # Compare all gross wages for eligibility. The election-pay exception
        # applies when computing the reduction under § 8-803(d).
        below_earnings_limit = gross_earnings < total_weekly_benefit
        # Preserve cents when subtracting two amounts stored as float32.
        earnings_for_reduction = np.round(
            gross_earnings.astype(np.float64)
            - election_judge_earnings * p.exclude_election_judge_earnings,
            2,
        )
        reduction = max_(earnings_for_reduction - p.disregard, 0)
        return where(
            below_earnings_limit,
            np.floor(max_(total_weekly_benefit - reduction, 0)),
            0,
        )
