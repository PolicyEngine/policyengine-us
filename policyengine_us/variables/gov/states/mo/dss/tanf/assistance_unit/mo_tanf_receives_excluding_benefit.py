from policyengine_us.model_api import *


class mo_tanf_receives_excluding_benefit(Variable):
    value_type = bool
    entity = Person
    label = "Receives a benefit that excludes them from the Missouri TANF unit"
    definition_period = MONTH
    reference = (
        "https://www.law.cornell.edu/regulations/missouri/13-CSR-40-2-310",
        "https://dssmanuals.mo.gov/temporary-assistance-case-management/0210-005-10/",
        "https://dssmanuals.mo.gov/wp-content/themes/mogovwp_dssmanuals/public/memos/memos_05/im96_05.html",
    )
    defined_for = StateCode.MO

    def formula(person, period, parameters):
        # Reported SSI (receives_ssi) counts too, which covers people the
        # model computes as $0.
        return (person("ssi", period) > 0) | person("receives_ssi", period)

    # The model's Missouri state supplement starts in January 2011.
    def formula_2011_01_01(person, period, parameters):
        # 13 CSR 40-2.310(1)(F) names SSI. DSS Manual 0210.005.10 also makes
        # recipients of Supplemental Payments and Supplemental Aid to the
        # Blind payee-only. mo_ssp covers Supplemental Aid to the Blind, and
        # Supplemental Nursing Care for people in facilities.
        receives_ssi = (person("ssi", period) > 0) | person("receives_ssi", period)
        return receives_ssi | (person("mo_ssp", period) > 0)
