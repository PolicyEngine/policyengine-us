from policyengine_us.model_api import *


class il_aabd_eligible_person(Variable):
    value_type = bool
    entity = Person
    definition_period = MONTH
    label = "Eligible person for Illinois Aid to the Aged, Blind or Disabled (AABD)"
    defined_for = StateCode.IL
    reference = (
        "https://www.law.cornell.edu/regulations/illinois/Ill-Admin-Code-tit-89-SS-113.70",
        "https://www.dhs.state.il.us/page.aspx?item=15913",
    )

    def formula(person, period, parameters):
        financial_eligible = person("il_aabd_financial_eligible_person", period)
        cash_status_eligible = person("il_aabd_cash_status_eligible_person", period)
        # A public institution rules out cash (section 113.70(a)). In other long
        # term care the need is a $30 allowance (WAG 11-01-01), which SSI's $30
        # rate already covers. SSI's $30 rate leaves out a protected stay (20 CFR
        # 416.212).
        # NOTE: adult residents still get the full need standard.
        child_in_facility = (
            person("ssi_medical_facility_rate_applies", period)
            & ~person("ssi_temporary_institutionalization_applies", period)
            & person("is_child", period.this_year)
        )
        return financial_eligible & cash_status_eligible & ~child_in_facility
