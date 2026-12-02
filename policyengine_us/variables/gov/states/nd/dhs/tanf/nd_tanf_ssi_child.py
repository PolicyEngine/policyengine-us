from policyengine_us.model_api import *


class nd_tanf_ssi_child(Variable):
    value_type = bool
    entity = Person
    label = "Child excluded from North Dakota TANF due to SSI"
    definition_period = MONTH
    reference = "https://www.nd.gov/dhs/policymanuals/40019/400_19_55_25.htm"
    defined_for = StateCode.ND

    def formula(person, period, parameters):
        is_child = person("is_tax_unit_dependent", period) & person(
            "is_person_demographic_tanf_eligible", period
        )
        ssi = person("ssi", period)
        reported_receipt = person("receives_ssi", period)
        amount_reported = person("nd_tanf_ssi_amount_reported", period)
        receives_ssi = (ssi > 0) | (reported_receipt & ~amount_reported)
        return is_child & receives_ssi
