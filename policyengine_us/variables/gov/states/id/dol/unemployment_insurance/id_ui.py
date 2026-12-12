from policyengine_us.model_api import *


class id_ui(Variable):
    """Annual Idaho regular unemployment insurance benefit.

    Not modeled: alternate and total-temporary-disability base periods;
    nonmonetary eligibility; successive-benefit-year requalification;
    disqualifications; pension, severance, workers' compensation, and other
    offsets; Extended Benefits and training extensions; work sharing; varying
    weekly earnings; benefit-year timing; ratios above 4.00; the unresolved
    official forecasted unemployment-rate series; and quarterly changes in the
    rate column within a benefit year under Idaho Code § 72-1367(3)(a)-(d),
    since one rate applies to the whole year. There is no dependent
    allowance. The wage and weekly inputs default to zero and are not imputed,
    so this program is inert in dataset microsimulation runs.
    """

    value_type = float
    entity = Person
    label = "Idaho Unemployment Insurance"
    unit = USD
    definition_period = YEAR
    defined_for = "id_ui_monetarily_eligible"
    reference = (
        "https://legislature.idaho.gov/statutesrules/idstat/Title72/T72CH13/SECT72-1329/",
        "https://legislature.idaho.gov/statutesrules/idstat/Title72/T72CH13/SECT72-1367/",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.states.id.dol.unemployment_insurance
        weeks_paid = max_(person("weeks_unemployed", period) - p.waiting_weeks, 0)
        return min_(
            person("id_ui_weekly_payable", period) * weeks_paid,
            person("id_ui_maximum_benefit_amount", period),
        )
