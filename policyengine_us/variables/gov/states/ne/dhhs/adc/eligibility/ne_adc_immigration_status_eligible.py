from policyengine_us.model_api import *


class ne_adc_immigration_status_eligible(Variable):
    value_type = bool
    entity = Person
    label = "Person meets Nebraska ADC immigration requirements"
    documentation = (
        "Set this directly for a person who qualifies under an immigration "
        "exception that the available immigration inputs do not capture."
    )
    definition_period = YEAR
    reference = (
        "https://rules.nebraska.gov/api/fileStorage/GetAsByteArray/chapter-pdfs/468%20NAC%202%20%2808-29-2022%29.pdf#page=1",
        "https://www.govinfo.gov/content/pkg/PLAW-104publ193/pdf/PLAW-104publ193.pdf#page=160",
    )

    def formula(person, period, parameters):
        status = person("immigration_status", period)
        is_permanent_resident = (
            status == status.possible_values.LEGAL_PERMANENT_RESIDENT
        )
        years_in_status = person("years_since_us_entry", period)
        wait = parameters(period).gov.hhs.tanf.five_year_bar_years
        # The credited quarters follow the same federal rule as the SNAP input.
        quarters = person("snap_alien_qualifying_quarters", period)
        passes_permanent_resident_test = (years_in_status >= wait) | (quarters >= 40)
        return person("is_citizen_or_legal_immigrant", period) & (
            ~is_permanent_resident | passes_permanent_resident_test
        )
