from policyengine_us.model_api import *


class nd_ui(Variable):
    """Annual North Dakota regular Unemployment Insurance benefit.

    Not modeled: non-monetary eligibility; disqualifications; the pension
    offset (NDCC 52-06-02(15)); requalification after a prior benefit year;
    ownership-interest wage caps; combined-wage claims; Extended Benefits; and
    a federally reimbursed suspension of the waiting week.

    Simplifications: the benefit year is treated as the calendar year, so the
    maximum benefit amount caps calendar-year benefits; and the maximum weekly
    benefit reflects the schedule in force on January 1 of the period.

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
        # PDF pages 1, 9
        "https://ndlegis.gov/cencode/t52c06.pdf#page=1",
        "https://www.jobsnd.com/sites/default/files/documents/jsnd-documents/UI/uiclaimantguidejsnd4003_0824%202026%20(1).pdf#page=25",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.states.nd.jsnd.unemployment_insurance
        weeks_paid = max_(person("weeks_unemployed", period) - p.waiting_weeks, 0)
        annual = person("nd_ui_weekly_payable", period) * weeks_paid
        return min_(annual, person("nd_ui_maximum_benefit_amount", period))
