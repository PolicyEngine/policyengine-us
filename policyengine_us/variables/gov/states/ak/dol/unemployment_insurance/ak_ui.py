from policyengine_us.model_api import *


class ak_ui(Variable):
    """Annual Alaska regular Unemployment Insurance benefit.

    Not modeled: alternate and extended base periods; non-monetary eligibility;
    disqualifications; pension, severance, and workers' compensation offsets;
    Extended Benefits, training extensions, work sharing; infirm adult
    dependents; custody and support tests; mid-year dependent changes; and the
    conditionally effective 2027 benefit schedule and dependent allowance.

    Microsimulation limitation: wage, quarter, weekly-earnings, and claimed-week
    inputs default to zero and are not imputed, so this program is inert in
    dataset runs unless those inputs are supplied.
    """

    value_type = float
    entity = Person
    label = "Alaska Unemployment Insurance"
    unit = USD
    definition_period = YEAR
    defined_for = "ak_ui_monetarily_eligible"
    reference = (
        "https://web.archive.org/web/20260115235544id_/https://codes.findlaw.com/ak/title-23-labor-and-workers-compensation/ak-st-sect-23-20-350/",
        "https://web.archive.org/web/20231003162315id_/http://www.touchngo.com/lglcntr/akstats/Statutes/Title23/Chapter20/Section375.htm",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.states.ak.dol.unemployment_insurance.mba
        weekly = person("ak_ui_weekly_payable", period)
        weeks = max_(person("weeks_unemployed", period) - p.waiting_weeks, 0)
        maximum = person("ak_ui_maximum_benefit_amount", period)
        return min_(weekly * weeks, maximum)
