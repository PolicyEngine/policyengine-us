from policyengine_us.model_api import *


class mt_tanf_immigration_status_eligible_person(Variable):
    value_type = bool
    entity = Person
    label = "Eligible person for the Montana TANF based on immigration status"
    definition_period = MONTH
    reference = (
        "https://www.govinfo.gov/content/pkg/PLAW-104publ193/pdf/PLAW-104publ193.pdf#page=161",  # 8 U.S.C. § 1613(a)–(b)
        "https://www.govinfo.gov/content/pkg/FR-1997-11-17/pdf/97-29851.pdf#page=72",  # 62 FR 61415
        "https://dphhs.mt.gov/assets/hcsd/tanfmanual/TANF301.2.pdf#page=9",
    )
    defined_for = StateCode.MT

    def formula(person, period, parameters):
        gov = parameters(period).gov
        p = gov.states.mt.dhs.tanf
        immigration_status = person("immigration_status", period.this_year)
        immigration_status_str = immigration_status.decode_to_str()
        has_qualifying_status = np.isin(
            immigration_status_str,
            p.qualified_noncitizen_status,
        )
        is_citizen = immigration_status == immigration_status.possible_values.CITIZEN

        is_subject_to_bar = np.isin(immigration_status_str, p.five_year_bar_statuses)
        individual_exemption = person(
            "mt_tanf_immigration_exempt_from_five_year_bar", period
        )

        year = period.this_year
        entry = person("mt_tanf_us_entry_date", year)
        qualified = person("mt_tanf_qualified_status_date", year)
        continuous_presence = person(
            "mt_tanf_continuous_presence_until_qualified", year
        )
        cutoff = np.datetime64("1996-08-22")  # 8 U.S.C. § 1613(a)
        grandfathered = (entry < cutoff) & ((qualified < cutoff) | continuous_presence)

        unspecified = np.datetime64(date.max)
        has_qualified_date = qualified != unspecified
        has_entry_date = entry != unspecified
        wait_start = where(has_entry_date, np.maximum(entry, qualified), qualified)
        start_month = wait_start.astype("datetime64[M]")
        anniversary_month = (
            start_month + MONTHS_IN_YEAR * gov.hhs.tanf.five_year_bar_years
        )
        # Retain the day offset. A February 29 start rolls to March 1
        # when the anniversary year has no February 29.
        anniversary = anniversary_month + (wait_start - start_month)
        assessment_date = person("mt_tanf_immigration_screen_date", period)
        first_day = np.datetime64(period.start.date)
        assessment_date = where(
            assessment_date.astype("datetime64[M]")
            == first_day.astype("datetime64[M]"),
            assessment_date,
            first_day,
        )
        past_bar = where(
            has_qualified_date,
            assessment_date >= anniversary,
            person("years_since_us_entry", year) >= gov.hhs.tanf.five_year_bar_years,
        )

        clears_bar = ~is_subject_to_bar | grandfathered | past_bar
        return is_citizen | individual_exemption | (has_qualifying_status & clears_bar)
