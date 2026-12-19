from policyengine_us.model_api import *


class ri_works_immigration_status_eligible(Variable):
    value_type = bool
    entity = Person
    label = "Meets the Rhode Island Works immigration requirements"
    definition_period = MONTH
    defined_for = StateCode.RI
    reference = (
        "https://webserver.rilegislature.gov/Statutes/TITLE40/40-5.2/40-5.2-10.htm",
        # PDF pages 45-46
        "https://risos-apa-production-public.s3.amazonaws.com/DHS/REG_13277_20250226153243922.pdf#page=45",
    )
    documentation = (
        "Section 2.5.6(C) treats U.S. nationals as citizens. Use CITIZEN "
        "for both. Supply years_since_us_entry as years in qualified status "
        "at the benefit month. This annual input defaults to five years, so "
        "an omitted duration satisfies the wait. An exemption waives only "
        "the wait, never the qualified status requirement."
    )

    def formula_2008_10_01(person, period, parameters):
        p = parameters(period).gov
        year = period.this_year
        status = person("immigration_status", year)
        citizen = status == status.possible_values.CITIZEN
        # Use the qualified list in force for the benefit month, including
        # midyear additions such as COFA residents.
        qualified = np.isin(
            status.decode_to_str(), p.dhs.immigration.qualified_noncitizen_status
        )
        years = person("years_since_us_entry", year)
        waited = years >= p.hhs.tanf.five_year_bar_years
        exempt = person("ri_works_five_year_bar_exempt", period)
        return citizen | (qualified & (waited | exempt))
