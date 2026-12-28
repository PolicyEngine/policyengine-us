from policyengine_us.model_api import *


class nc_scca_child_eligible(Variable):
    value_type = bool
    entity = Person
    label = "North Carolina Subsidized Child Care Assistance (SCCA) program child eligibility"
    reference = (
        "https://policies.ncdhhs.gov/wp-content/uploads/FINAL-Chapter-7-Family-definition-and-determining-income-eligibility-08-05-24.pdf#page=2",
        "http://reports.oah.state.nc.us/ncac/title%2010a%20-%20health%20and%20human%20services/chapter%2010%20-%20subsidized%20child%20care/10a%20ncac%2010%20.1004.pdf",
    )
    definition_period = MONTH
    defined_for = StateCode.NC

    def formula(person, period, parameters):
        age_eligible = person("nc_scca_child_age_eligible", period.this_year)
        income_eligible = person("nc_scca_child_income_eligible", period)
        cps_eligible = person("nc_scca_cps_eligible", period)
        return cps_eligible | (age_eligible & income_eligible)
