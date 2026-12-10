from policyengine_us.model_api import *


class ri_ui(Variable):
    """Annual Rhode Island regular unemployment insurance benefit.

    Dependents' allowance: the model counts the tax unit's dependents under 18
    and gives them to the tax unit head when the head is claiming (monetarily
    eligible, unemployed past the waiting week, and earning less than the
    weekly benefit rate), otherwise to a claiming spouse, so only a person to
    whom benefits are payable takes the allowance, and only one claimant takes
    it for each dependent (§ 28-44-6(b)(1), (b)(5)).

    Waiting week: § 28-44-14(a) lets a week serve only if the claimant is
    totally unemployed in it or "has earned remuneration for services
    performed in an amount less than his or her weekly benefit rate". The
    model applies one weekly earnings amount to every week, including the
    waiting week, so earnings at or above the rate pay nothing.

    Not modeled: alternate and extended base periods; non-monetary eligibility;
    disqualifications; pension, severance, and workers' compensation offsets;
    Extended Benefits and training extensions; work sharing; lag-day benefits;
    requalification after a preceding benefit year; dependents age 18 or older
    who cannot work because of incapacity; dependency/custody adjudication,
    including a dependent who is not the receiving claimant's own child; the
    § 28-44-7 rounding of partial-week wages up to the next dollar for weeks
    after June 30, 2029 (whole-dollar earnings are unaffected); and the
    natural-disaster or state-of-emergency waiting-week waiver.

    Parameter values start in 2025, so periods before 2025 are not modeled.

    Microsimulation limitation: the wage and quarter inputs default to 0 and
    are not imputed, so this program is inert in dataset runs unless its direct
    inputs are supplied through the household calculator.
    """

    value_type = float
    entity = Person
    label = "Rhode Island Unemployment Insurance"
    unit = USD
    definition_period = YEAR
    reference = (
        "https://webserver.rilegislature.gov/Statutes/TITLE28/28-44/28-44-6.htm",
        "https://webserver.rilegislature.gov/Statutes/TITLE28/28-44/28-44-9.htm",
        "https://webserver.rilegislature.gov/Statutes/TITLE28/28-44/28-44-14.htm",
    )
    defined_for = "ri_ui_monetarily_eligible"

    def formula(person, period, parameters):
        p = parameters(period).gov.states.ri.dlt.unemployment_insurance
        wba = person("ri_ui_weekly_benefit_amount", period)
        earnings = person("ri_ui_gross_weekly_earnings", period)
        # § 28-44-14(c) pays benefits only for weeks after a waiting week,
        # which needs earnings below the weekly benefit rate (§ 28-44-14(a)).
        waiting_week_served = earnings < wba
        weeks = where(
            waiting_week_served,
            max_(person("weeks_unemployed", period) - p.waiting_weeks, 0),
            0,
        )
        mba = person("ri_ui_maximum_benefit_amount", period)
        # § 28-44-9 caps total benefit dollars, not the count of paid weeks.
        # Dependents' allowances are expressly in addition to that total, so
        # the cap applies to the weekly benefit before the allowance.
        base_weekly = person("ri_ui_weekly_base_payable", period)
        # The weekly payable amount adds the allowance, prorated for a partial
        # week and rounded down under § 28-44-6(b)(1) and (b)(4).
        weekly = person("ri_ui_weekly_payable", period)
        dependent_weekly = weekly - base_weekly
        base_total = min_(base_weekly * weeks, mba)
        # § 28-44-6(b)(1) pays the allowance for each week in which benefits
        # are payable, so it stops once the maximum benefit amount is used up.
        # A final week paid only the rest of that amount still counts as one.
        # Divide whole cents as integers: a float32 quotient can land just
        # above a whole number of weeks ($2,485 / $49.70) and add a week.
        mba_cents = np.round(np.asarray(mba, dtype=np.float64) * 100).astype(np.int64)
        base_cents = np.round(np.asarray(base_weekly, dtype=np.float64) * 100).astype(
            np.int64
        )
        weeks_to_exhaust = np.where(
            base_cents > 0, -(-mba_cents // np.maximum(base_cents, 1)), 0
        )
        payable_weeks = min_(weeks, weeks_to_exhaust)
        return base_total + dependent_weekly * payable_weeks
