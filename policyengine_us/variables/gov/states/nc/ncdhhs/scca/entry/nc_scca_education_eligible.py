from policyengine_us.model_api import *


class nc_scca_education_eligible(Variable):
    value_type = bool
    entity = Person
    definition_period = MONTH
    label = "Meets the NC SCCA education need in the service month"
    documentation = "Set from verified monthly qualifying enrollment when known. Annual enrollment flags are a proxy otherwise."
    reference = (
        "http://reports.oah.state.nc.us/ncac/title%2010a%20-%20health%20and%20human%20services/chapter%2010%20-%20subsidized%20child%20care/10a%20ncac%2010%20.0905.pdf",
        # PDF pages 9-11
        "https://policies.ncdhhs.gov/wp-content/uploads/Chapter-5-CN-25-3-Establishing-Need-and-Plan-of-Care.pdf#page=9",
    )

    def formula(person, period, parameters):
        year = period.this_year
        school = person("is_in_k12_school", year) | person(
            "is_in_secondary_school", year
        )
        postsecondary = (
            person("is_full_time_student", year)
            | person("is_part_time_college_student", year)
            | person("technical_institution_student", year)
        )
        graduate = person("nc_scca_is_graduate_student", period)
        months = person("nc_scca_postsecondary_months_at_determination", period)
        limit = parameters(
            period
        ).gov.states.nc.ncdhhs.scca.need.postsecondary_month_limit
        return school | (postsecondary & ~graduate & (months < limit))
