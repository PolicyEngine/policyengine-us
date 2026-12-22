from policyengine_us.model_api import *


class la_ui_max_weeks(Variable):
    value_type = int
    entity = Person
    label = "Louisiana UI maximum weeks"
    unit = "week"
    definition_period = YEAR
    defined_for = StateCode.LA
    reference = (
        "https://www.legis.la.gov/Legis/LawPrint.aspx?d=83608",
        "https://www.legis.la.gov/legis/ViewDocument.aspx?d=1475235#page=18",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.states.la.lwc.unemployment_insurance
        # Annual modeling uses the rate for claims filed in July: from 2026, the
        # July semiannual determination under Act 184; for 2025, the rates
        # published before July.
        july = period.first_month.offset(6, "month")
        rate = parameters(
            july
        ).gov.states.la.lwc.unemployment_insurance.duration.average_unemployment_rate
        return p.duration.weeks.calc(rate)
