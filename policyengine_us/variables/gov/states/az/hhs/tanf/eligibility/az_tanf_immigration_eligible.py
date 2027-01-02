from datetime import date

from policyengine_us.model_api import *


class az_tanf_qualified_entry_date(Variable):
    value_type = date
    entity = Person
    label = "Date the Arizona TANF qualified-residence clock began"
    documentation = (
        "Enter the start of continuous U.S. residence in qualifying status. If "
        "omitted, Arizona TANF uses years_since_us_entry, including its default."
    )
    definition_period = YEAR
    default_value = date.max


class az_tanf_continuous_residence_start(Variable):
    value_type = date
    entity = Person
    label = "Start of continuous physical presence for Arizona TANF"
    documentation = (
        "Supply the date of physical entry with continuous presence through "
        "qualification. Enter it for a parent who has lived in the US since "
        "before August 22, 1996 and became a permanent resident less than "
        "five years ago."
    )
    definition_period = YEAR
    default_value = date.max
    reference = "https://www.govinfo.gov/content/pkg/FR-1997-11-17/html/97-29851.htm"


class az_tanf_immigration_bar_exception(Variable):
    value_type = bool
    entity = Person
    label = "Meets an Arizona TANF five-year bar exception this month"
    documentation = (
        "Supply true only for verified TANF immigration eligibility this month, "
        "such as refugee-equivalent humanitarian parole or military connection. "
        "Also enter true for a permanent resident previously admitted as a "
        "refugee, granted asylum or withholding of deportation, or admitted "
        "as a Cuban or Haitian entrant or an Amerasian immigrant. "
        "For a person outside the qualified statuses, verify independent "
        "refugee-equivalent eligibility. Neither TPS nor ordinary parole suffices."
    )
    definition_period = MONTH
    reference = (
        "https://dbmefaapolicy.azdes.gov/FAA3/CA_Qualified_Noncitizens.html",
        "https://uscode.house.gov/us/usc/t8/s1613/#b-1",
        "https://www.congress.gov/117/plaws/publ128/PLAW-117publ128.pdf#page=8",
    )

    def formula(person, period, parameters):
        return person.filled_array(False)


class az_tanf_ordinary_parole(Variable):
    value_type = bool
    entity = Person
    label = "Arizona TANF parole without refugee-equivalent benefits"
    documentation = "Enter true only for parole that does not confer refugee treatment."
    definition_period = YEAR
    default_value = False
    reference = "https://www.congress.gov/117/plaws/publ43/PLAW-117publ43.pdf#page=35"


class az_tanf_immigration_eligible(Variable):
    value_type = bool
    entity = Person
    label = "Meets the Arizona TANF citizenship or immigration requirement"
    definition_period = MONTH
    reference = (
        "https://www.azleg.gov/ars/46/00292.htm",
        "https://dbmefaapolicy.azdes.gov/FAA3/CA_Qualified_Noncitizens.html",
        "https://dbmefaapolicy.azdes.gov/FAA3/LPR_Additional_Requirements.html",
        "https://www.govinfo.gov/content/pkg/PLAW-104publ193/pdf/PLAW-104publ193.pdf#page=161",
    )
    defined_for = StateCode.AZ

    def formula_1997_08_01(person, period, parameters):
        year = period.this_year
        status = person("immigration_status", year)
        statuses = status.possible_values
        tanf = parameters(period).gov.hhs.tanf
        compact = status == statuses.COFA_RESIDENT
        ordinary = (status == statuses.PAROLED_ONE_YEAR) & person(
            "az_tanf_ordinary_parole", year
        )
        exempt = (
            np.isin(status.decode_to_str(), tanf.bar_exempt_immigration_statuses)
            & ~ordinary
        )
        exempt |= compact | (status == statuses.T_STATUS_OR_PRIMA_FACIE_APPLICATION)
        if period.start.year >= 2002:
            exempt |= person("is_snap_alien_military_connected", year)
        verified = person("az_tanf_immigration_bar_exception", period)

        entry = person("az_tanf_qualified_entry_date", year)
        cutoff = np.datetime64("1996-08-22")
        month = np.datetime64(str(period), "M")
        wait = np.timedelta64(int(tanf.five_year_bar_years * MONTHS_IN_YEAR), "M")
        past_bar_from_date = (entry < cutoff) | (
            month >= entry.astype("datetime64[M]") + wait
        )

        # Estimate pre-cutoff entry from elapsed years when only the annual clock is supplied.
        elapsed = person("years_since_us_entry", year)
        days_since_cutoff = (month.astype("datetime64[D]") - cutoff).astype(int)
        past_bar_from_years = (elapsed >= tanf.five_year_bar_years) | (
            elapsed * 365.2425 > days_since_cutoff
        )
        past_bar = where(
            entry == np.datetime64(date.max), past_bar_from_years, past_bar_from_date
        )
        # DOJ interim guidance, Part IV.B. Physical entry governs the
        # cutoff, while qualified entry starts the five-year wait.
        residence = person("az_tanf_continuous_residence_start", year)
        grandfathered = (residence < cutoff) & (
            (entry == np.datetime64(date.max))
            | (entry.astype("datetime64[M]") <= month)
        )
        past_bar |= grandfathered
        # The annual flag misses the first partial year of Compact eligibility.
        statuses_this_month = parameters(
            period
        ).gov.dhs.immigration.qualified_noncitizen_status
        qualified = where(
            compact,
            "COFA_RESIDENT" in statuses_this_month,
            person("is_citizen_or_legal_immigrant", year),
        )
        return (
            (status == statuses.CITIZEN) | verified | (qualified & (exempt | past_bar))
        )


class az_tanf_immigration_excluded_members(Variable):
    value_type = int
    entity = SPMUnit
    label = "SPM unit members excluded from Arizona TANF by immigration status"
    definition_period = MONTH
    defined_for = StateCode.AZ

    def formula_1997_08_01(spm_unit, period, parameters):
        return spm_unit.sum(~spm_unit.members("az_tanf_immigration_eligible", period))
