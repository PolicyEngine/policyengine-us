from policyengine_us.model_api import *


class nc_scca_age_group(Variable):
    value_type = int
    entity = Person
    label = "North Carolina SCCA age group"
    definition_period = YEAR
    reference = "https://ncchildcare.ncdhhs.gov/Portals/0/documents/pdf/M/Market_Rates_Centers_Eff_10-1.pdf?ver=9w52alSPhmrmo0N9gGVMEw%3d%3d#page=1"

    def formula(person, period, parameters):
        """
        Returns the age group for NC SCCA market rates:
        1 - Infants and toddlers (under 2)
        2 - Two-year-olds (2 to <3)
        3 - Three- to five-year-olds (3 to school age)
        4 - School age (at or above the school age threshold)

        The age.group scale assigns groups 1 to 3; school-age children
        get age.school_age_group instead.
        """
        age = person("age", period)
        is_school_age = person("nc_scca_is_school_age", period)
        p = parameters(period).gov.states.nc.ncdhhs.scca.age
        return where(is_school_age, p.school_age_group, p.group.calc(age))
