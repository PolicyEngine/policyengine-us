from datetime import date

from policyengine_us.model_api import *


class il_tanf_immigration_status_eligible_person(Variable):
    value_type = bool
    entity = Person
    label = "Eligible person for the Illinois TANF based on immigration status"
    definition_period = MONTH
    reference = (
        "https://ftp.ilga.gov/JCAR/AdminCode/089/089001120B00100R.html",  # 89 Ill. Adm. Code 112.10
        "https://uscode.house.gov/us/usc/t8/s1612/",  # 8 USC 1612(b)(2)(A)(ii), (b)(3)(A)
        "https://www.dhs.state.il.us/page.aspx?item=13098",  # PM 03-01-02
        "https://www.dhs.state.il.us/page.aspx?item=13105",  # PM 03-01-02-c
        "https://www.dhs.state.il.us/page.aspx?item=13175",  # PM 03-01-02-d
        "https://www.dhs.state.il.us/page.aspx?item=13183",  # PM 03-01-02-g
    )
    defined_for = StateCode.IL

    def formula(person, period, parameters):
        p = parameters(period).gov.states.il.dhs.tanf
        immigration_status = person("immigration_status", period.this_year)
        immigration_status_str = immigration_status.decode_to_str()
        has_qualifying_status = np.isin(
            immigration_status_str,
            p.qualified_noncitizen_statuses,
        )
        is_citizen = immigration_status == immigration_status.possible_values.CITIZEN

        return has_qualifying_status | is_citizen

    def formula_1996_08_01(person, period, parameters):
        eligible_status = il_tanf_immigration_status_eligible_person.formula(
            person, period, parameters
        )
        year = period.this_year
        status = person("immigration_status", year)
        lpr = status == status.possible_values.LEGAL_PERMANENT_RESIDENT
        admission = person("il_tanf_lpr_admission_date", year)
        # Model the cutoff and fifth anniversary in their full payment months.
        # Fall back to years_since_us_entry when no admission date is supplied,
        # and exempt LPRs admitted before August 22, 1996 (8 USC 1613(a)).
        wait_years = parameters(period.stop).gov.states.il.dhs.tanf.lpr_wait_years
        wait_months = int(round(float(wait_years) * MONTHS_IN_YEAR))
        has_admission_date = admission < np.datetime64(date.max, "D")
        safe_admission = where(
            has_admission_date, admission, np.datetime64("1970-01-01", "D")
        )
        pre_prwora = safe_admission < np.datetime64("1996-08-22", "D")
        first_eligible_month = safe_admission.astype("datetime64[M]") + np.timedelta64(
            wait_months, "M"
        )
        payment_month = np.datetime64(period.start.date, "M")
        meets_date_wait = pre_prwora | (payment_month >= first_eligible_month)
        meets_years_wait = person("years_since_us_entry", year) >= wait_years
        meets_wait = where(has_admission_date, meets_date_wait, meets_years_wait)
        exempt = person("il_tanf_lpr_wait_exempt", year)
        return eligible_status & (~lpr | meets_wait | exempt)

    def formula_1997_07_01(person, period, parameters):
        eligible = il_tanf_immigration_status_eligible_person.formula_1996_08_01(
            person, period, parameters
        )
        year = period.this_year
        status = person("immigration_status", year)
        entrant = status == status.possible_values.CUBAN_HAITIAN_ENTRANT
        # Federal TANF protection runs from the grant of entrant status.
        years_since_grant = person("years_since_us_entry", year)
        return eligible | (entrant & (years_since_grant < 5))
