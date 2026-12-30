from policyengine_us.model_api import *


class me_ssp_ineligible_spouse_standard(Variable):
    value_type = float
    entity = Person
    label = "Maine SSP monthly ineligible spouse income exclusion"
    unit = USD
    definition_period = MONTH
    defined_for = StateCode.ME
    reference = (
        "https://web.archive.org/web/20170221181345id_/https://www1.maine.gov/sos/cec/rules/10/144/ch332/144c332-appendices-charts.doc",
        "https://web.archive.org/web/20201022065151id_/https://www.maine.gov/sos/cec/rules/notices/2018/091218.html",
        "https://web.archive.org/web/20260708003622id_/https://www.maine.gov/sos/sites/maine.gov.sos/files/inline-files/144c332-App.-2025-101%20NSC_0.docx",
    )

    def formula_2015_01_01(person, period, parameters):
        p = parameters(period).gov.states.me.dhhs.ssp
        return p.ineligible_spouse_standard

    def formula_2018_09_09(person, period, parameters):
        # MC Rule 287 replaced the printed amount in Chart 3.5 with half
        # the individual federal rate, regardless of living arrangement.
        return parameters(period).gov.ssa.ssi.amount.individual / 2
