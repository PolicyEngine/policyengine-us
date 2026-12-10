from policyengine_us.model_api import *


class al_ui(Variable):
    """Annual Alabama regular Unemployment Insurance benefit.

    Section 25-4-74(a) limits a claimant's "total amount of benefits," not the
    number of reduced-payment weeks. Thus partial claimants may claim beyond
    the full-benefit-week multiple until the dollar account or benefit year
    ends. One unpaid waiting week is removed under section 25-4-73(c).

    Each annual input describes one claim whose benefit year the simulated year
    covers; no balance crosses January 1, so a cross-year claim is represented
    wholly in one selected year. YEAR variables read parameters on January 1.

    Not modeled: alternate base periods; the eight-times-prior-WBA succeeding-
    year test; non-monetary eligibility; disqualifications; pension, severance,
    workers' compensation and other offsets; five approved-training weeks;
    Extended Benefits; work sharing; and claim-specific publication timing for
    the third-quarter unemployment rate. Alabama has no modeled dependent
    allowance because no sourced provision supplies one.

    Microsimulation limitation: claim wage and weekly-earnings inputs default
    to zero and are not imputed, so this program is inert in dataset runs.
    """

    value_type = float
    entity = Person
    label = "Alabama Unemployment Insurance"
    unit = USD
    definition_period = YEAR
    defined_for = "al_ui_monetarily_eligible"
    reference = (
        "https://alaleg.gov/code-of-alabama?section=25-4-73",
        "https://alaleg.gov/code-of-alabama?section=25-4-74",
    )

    def formula(person, period, parameters):
        waiting = parameters(
            period
        ).gov.states.al.dol.unemployment_insurance.waiting_weeks
        # Section 25-4-3 makes the benefit year one year; the waiting week is
        # within it, so no claim can contain more than 51 payable weeks.
        payable_weeks = clip(person("weeks_unemployed", period) - waiting, 0, 51)
        return min_(
            payable_weeks * person("al_ui_weekly_payable", period),
            person("al_ui_maximum_benefit_amount", period),
        )
