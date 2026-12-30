from policyengine_us.model_api import *


class nc_scca_cps_eligible(Variable):
    value_type = bool
    entity = Person
    definition_period = MONTH
    label = "Qualifies for NC SCCA through in-home Child Protective Services"
    defined_for = StateCode.NC
    reference = (
        "http://reports.oah.state.nc.us/ncac/title%2010a%20-%20health%20and%20human%20services/chapter%2010%20-%20subsidized%20child%20care/10a%20ncac%2010%20.0906.pdf",
        "http://reports.oah.state.nc.us/ncac/title%2010a%20-%20health%20and%20human%20services/chapter%2010%20-%20subsidized%20child%20care/10a%20ncac%2010%20.1004.pdf",
        "https://policies.ncdhhs.gov/wp-content/uploads/Chapter-4-RED-CN-26-03-Application-Eligibility-Determination-Documentation-2.pdf#page=10",
        # PDF pages 14-16
        "https://policies.ncdhhs.gov/wp-content/uploads/Chapter-5-CN-25-3-Establishing-Need-and-Plan-of-Care.pdf#page=14",
    )

    def formula(person, period, parameters):
        limit = parameters(period).gov.states.nc.ncdhhs.scca.age.limit.disabled
        referral = person("nc_scca_has_cps_referral", period)
        continuing = person("nc_scca_cps_certification_continues", period)
        return (
            (referral | continuing)
            & ~person("is_in_foster_care", period)
            & (person("age", period.this_year) < limit)
        )
