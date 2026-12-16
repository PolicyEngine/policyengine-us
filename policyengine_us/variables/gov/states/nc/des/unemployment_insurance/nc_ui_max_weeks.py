from policyengine_us.model_api import *


class nc_ui_max_weeks(Variable):
    value_type = int
    entity = Person
    label = "North Carolina UI maximum weeks of regular benefits"
    unit = "week"
    definition_period = YEAR
    reference = "https://www.ncleg.gov/EnactedLegislation/Statutes/HTML/BySection/Chapter_96/GS_96-14.3.html"
    defined_for = StateCode.NC

    def formula_2026(person, period, parameters):
        january = parameters(period).gov.states.nc.des.unemployment_insurance.duration
        july = parameters(
            period.start.offset(6, MONTH)
        ).gov.states.nc.des.unemployment_insurance.duration
        claim_month = person("nc_ui_claim_month", period)

        # The schedule uses strict rate cutoffs, while a single-amount scale
        # includes each bracket's lower threshold. Move the rate down by
        # one representable step so exact cutoffs stay in the lower bracket.
        january_weeks = january.weeks.calc(
            np.array([np.nextafter(january.state_unemployment_rate, 0.0)])
        )[0]
        july_weeks = july.weeks.calc(
            np.array([np.nextafter(july.state_unemployment_rate, 0.0)])
        )[0]
        return where(claim_month >= 7, july_weeks, january_weeks)
