from policyengine_us.model_api import *


class ga_ui_max_weeks(Variable):
    """Statewide cap expressed in weeks at the full weekly benefit amount."""

    value_type = int
    entity = Person
    label = "Georgia UI maximum number of full benefit weeks"
    unit = "week"
    definition_period = YEAR
    defined_for = StateCode.GA
    # PDF pages 68, 70
    reference = (
        "https://www.legis.ga.gov/api/document/docs/default-source/joint-features-document-library/t34-%28v26%29-pdf.pdf#page=68",
        "https://rules.sos.ga.gov/GAC/300-2-4",
    )

    def formula_2026(person, period, parameters):
        first_half = parameters(
            period.start
        ).gov.states.ga.dol.unemployment_insurance.duration
        second_half = parameters(
            period.start.offset(6, MONTH)
        ).gov.states.ga.dol.unemployment_insurance.duration
        # Candidate: us-ga:ui-duration-calendar-half-year
        starts_in_second_half = person("ga_ui_claim_filing_month", period) >= 7
        rate = where(
            starts_in_second_half,
            second_half.unemployment_rate,
            first_half.unemployment_rate,
        )
        # The scale includes its lower thresholds. Move the rate down one
        # representable step so the statutory upper endpoints are inclusive.
        scale_rate = max_(np.nextafter(rate, -np.inf), 0)
        return first_half.weeks.calc(scale_rate)
