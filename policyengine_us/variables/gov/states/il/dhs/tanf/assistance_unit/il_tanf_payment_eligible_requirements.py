from policyengine_us.model_api import *


class il_tanf_payment_eligible_requirements(Variable):
    value_type = bool
    entity = Person
    definition_period = MONTH
    label = "Eligible requirements for Illinois Temporary Assistance for Needy Families (TANF) payment"
    reference = (
        "https://www.law.cornell.edu/regulations/illinois/Ill-Admin-Code-tit-89-SS-112.10",
        "https://www.dhs.state.il.us/page.aspx?item=13251",
        "https://www.law.cornell.edu/regulations/illinois/Ill-Admin-Code-tit-89-SS-112.300",  # (h)
    )
    defined_for = StateCode.IL

    def formula(person, period, parameters):
        immigration_status_eligible = person(
            "il_tanf_immigration_status_eligible_person", period
        )
        ssi = person("ssi", period)
        receives_ssi = (ssi > 0) | person("receives_ssi", period)
        # 112.300(h) bars a foster child from cash, pregnant or not, except in
        # Independent Living. Treat a youth who heads a tax unit as independent.
        foster_child = person("is_in_foster_care", period) & person(
            "is_tax_unit_dependent", period
        )

        return ~receives_ssi & ~foster_child & immigration_status_eligible
