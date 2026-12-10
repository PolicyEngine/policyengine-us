from policyengine_us.model_api import *


class nd_ui(Variable):
    """Annual North Dakota regular Unemployment Insurance benefit.

    Not modeled: alternate and extended base periods; non-monetary eligibility;
    disqualifications; pension, severance, and workers' compensation offsets;
    requalification after a prior benefit year; ownership-interest wage caps;
    combined-wage claims; Extended Benefits; training extensions; work sharing;
    and a federally reimbursed suspension of the waiting week.

    Microsimulation limitation: wage, quarter, weekly-earnings, and weeks-
    unemployed inputs default to zero and are not imputed, so this program is
    inert in dataset runs unless those direct inputs are supplied.
    """

    value_type = float
    entity = Person
    label = "North Dakota Unemployment Insurance"
    unit = USD
    definition_period = YEAR
    defined_for = "nd_ui_monetarily_eligible"
    reference = (
        "https://ndlegis.gov/cencode/t52c06.pdf#page=1",
        "https://ndlegis.gov/cencode/t52c06.pdf#page=9",
        "https://www.jobsnd.com/sites/default/files/documents/UI/uiclaimantguidejsnd4003_0824%202026%20(1).pdf#page=25",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.states.nd.jsnd.unemployment_insurance
        weeks_paid = max_(person("weeks_unemployed", period) - p.waiting_weeks, 0)
        annual = person("nd_ui_weekly_payable", period) * weeks_paid
        return min_(annual, person("nd_ui_maximum_benefit_amount", period))
