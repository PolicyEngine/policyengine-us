from policyengine_us.model_api import *


class ri_ui(Variable):
    """Annual Rhode Island regular unemployment insurance benefit.

    Dependents' allowance: the model counts the tax unit's dependents under 18
    and gives them to the tax unit head when the head is claiming (monetarily
    eligible, unemployed past the waiting week, and owed a weekly benefit),
    otherwise to a claiming spouse, so only a person to whom benefits are
    payable takes the allowance, and only one claimant takes it for each
    dependent (§ 28-44-6(b)(1), (b)(5)).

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
        weekly = person("ri_ui_weekly_payable", period)
        weeks = max_(person("weeks_unemployed", period) - p.waiting_weeks, 0)
        mba = person("ri_ui_maximum_benefit_amount", period)
        # § 28-44-9 caps total benefit dollars, not the count of paid weeks.
        # Dependents' allowances are expressly in addition to that total.
        base_wba = person("ri_ui_weekly_benefit_amount", period)
        full_allowance = person("ri_ui_dependent_allowance", period)
        # Invert weekly = partial base * (1 + allowance / full WBA), so the
        # maximum benefit amount caps base benefits while allowances remain
        # additional under § 28-44-9.
        base_weekly = where(
            base_wba + full_allowance > 0,
            weekly * base_wba / (base_wba + full_allowance),
            0,
        )
        dependent_weekly = weekly - base_weekly
        base_total = min_(base_weekly * weeks, mba)
        # § 28-44-6(b)(1) pays the allowance only for weeks in which benefits
        # are payable, so it stops once the maximum benefit amount is used up.
        # A final partial payment counts as that fraction of a week.
        paid_weeks = np.divide(
            base_total,
            base_weekly,
            out=np.zeros_like(base_total),
            where=base_weekly > 0,
        )
        return base_total + dependent_weekly * paid_weeks
