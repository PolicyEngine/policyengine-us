from policyengine_us.model_api import *


class ne_ui(Variable):
    """Annual Nebraska regular Unemployment Insurance benefit.

    Not modeled: the alternative base period; non-monetary eligibility;
    disqualifications and the separation reductions in § 48-626(3)-(4);
    pension, severance, workers' compensation, and other-remuneration offsets;
    Extended Benefits and training extensions; work sharing; the statutory
    wage exclusions; dependents (the agency mentions them but the supplied
    law provides no allowance rule); and the benefit-year expiration after
    12 months. The waiting week is never paid and is deducted here.

    Microsimulation limitation: the wage and weekly-earnings inputs default
    to zero and are not imputed, so this program is inert in dataset runs.

    Coverage starts in 2025: the maximum weekly benefit amount and minimum
    base period wages hold values only from 2025 on, so earlier years have
    no parameter values.
    """

    value_type = float
    entity = Person
    label = "Nebraska Unemployment Insurance"
    unit = USD
    definition_period = YEAR
    defined_for = "ne_ui_monetarily_eligible"
    reference = (
        "https://nebraskalegislature.gov/laws/statutes.php?statute=48-626",
        "https://nebraskalegislature.gov/laws/statutes.php?statute=48-627",
        "https://dol.nebraska.gov/webdocs/getfile/237d2295-088b-483c-82c5-f22f3a1aae32#page=11",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.states.ne.dol.unemployment_insurance
        weekly_payable = person("ne_ui_weekly_payable", period)
        maximum_benefit_amount = person("ne_ui_maximum_benefit_amount", period)
        weeks_claimed = max_(person("weeks_unemployed", period), 0)
        weeks_paid = max_(weeks_claimed - p.waiting_weeks, 0)
        return min_(weekly_payable * weeks_paid, maximum_benefit_amount)
