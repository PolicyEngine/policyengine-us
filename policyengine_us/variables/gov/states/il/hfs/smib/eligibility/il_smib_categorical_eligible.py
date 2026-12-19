from policyengine_us.model_api import *


class il_smib_categorical_eligible(Variable):
    value_type = bool
    entity = Person
    label = "Illinois SMIB categorical eligibility"
    definition_period = MONTH
    documentation = (
        "Eligible for SMIB based on categorical eligibility: "
        "receiving AABD, TANF, or SSI benefits."
    )
    reference = (
        "https://www.ilga.gov/commission/jcar/admincode/089/089001200D00700R.html",
        "https://www.dhs.state.il.us/page.aspx?item=18694",
    )
    defined_for = StateCode.IL

    def formula(person, period, parameters):
        # AABD recipient
        is_aabd = person("il_aabd_eligible_person", period)
        in_tanf_case = person("il_tanf_payment_eligible_parent", period) | person(
            "il_tanf_payment_eligible_child", period
        )
        # Active enrollment includes authorized zero-grant months (PM 22-07-02-b).
        enrolled = person.spm_unit("is_tanf_enrolled", period)
        takes_up = person.spm_unit("takes_up_tanf_if_eligible", period.this_year)
        paid = person.spm_unit("il_tanf", period) > 0
        is_tanf = in_tanf_case & (enrolled | (takes_up & paid))
        # SSI recipient
        is_ssi = person("is_ssi_eligible", period)
        return is_aabd | is_tanf | is_ssi
