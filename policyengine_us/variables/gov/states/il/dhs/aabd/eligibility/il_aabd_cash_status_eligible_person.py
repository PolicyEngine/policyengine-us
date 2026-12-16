from policyengine_us.model_api import *


class il_aabd_cash_status_eligible_person(Variable):
    value_type = bool
    entity = Person
    definition_period = MONTH
    label = "Meets Illinois AABD cash status requirements"
    defined_for = "il_aabd_non_financial_eligible_person"
    reference = (
        "https://www.dhs.state.il.us/page.aspx?item=15910",
        "https://www.dhs.state.il.us/page.aspx?item=14430",
    )

    def formula(person, period, parameters):
        institutional_status = person.spm_unit("il_aabd_institutional_status", period)
        medical_only = institutional_status == institutional_status.possible_values.C

        receives_ssi = person("ssi", period) > 0
        income_precludes_ssi = person("uncapped_ssi", period) <= 0
        return ~medical_only & (receives_ssi | income_precludes_ssi)
