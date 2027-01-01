from policyengine_us.model_api import *


class il_tanf_payment_eligible_parent(Variable):
    value_type = bool
    entity = Person
    definition_period = MONTH
    label = "Eligible parent for Illinois Temporary Assistance for Needy Families (TANF) payment"
    reference = (
        "https://ftp.ilga.gov/JCAR/AdminCode/089/08900112sections.html",  # 89 Ill. Adm. Code 112.300
        "https://www.dhs.state.il.us/page.aspx?item=13494",  # PM 04-01-04
        "https://www.dhs.state.il.us/page.aspx?item=13506",  # PM 04-01-07-a
        "https://www.dhs.state.il.us/page.aspx?item=15286",  # PM 08-01-07-c
    )
    defined_for = StateCode.IL

    def formula(person, period, parameters):
        adult = person("il_tanf_adult_in_filing_unit", period)
        eligible_requirements = person("il_tanf_payment_eligible_requirements", period)

        outside = person("il_tanf_disability_excluded_parent", period)
        return adult & eligible_requirements & ~outside
