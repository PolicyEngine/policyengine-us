from policyengine_us.model_api import *


class il_tanf_immigration_status_eligible_person(Variable):
    value_type = bool
    entity = Person
    label = "Eligible person for the Illinois TANF based on immigration status"
    definition_period = MONTH
    reference = (
        "https://www.ilga.gov/commission/jcar/admincode/089/089001120A00100R.html",  # 89 Ill. Adm. Code 112.10
        "https://www.dhs.state.il.us/page.aspx?item=13098",  # PM 03-01-02
        "https://www.dhs.state.il.us/page.aspx?item=13105",  # PM 03-01-02-c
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
        # The August 22 effective date falls within the August payment month.
        wait_years = parameters(period.stop).gov.states.il.dhs.tanf.lpr_wait_years
        first_eligible_month = admission.astype("datetime64[M]") + (
            wait_years * MONTHS_IN_YEAR
        )
        payment_month = np.datetime64(period.start.date, "M")
        meets_wait = payment_month >= first_eligible_month
        exempt = person("il_tanf_lpr_wait_exempt", year)
        return eligible_status & (~lpr | meets_wait | exempt)
