from policyengine_us.model_api import *


class ca_calworks_child_care_in_school_age_classroom(Variable):
    value_type = bool
    entity = Person
    label = "Kindergartner under six in a California center classroom licensed for school-age children"
    documentation = (
        "California pays its school-age ceilings for a kindergartner under six "
        "in a child care center classroom licensed for school-age children, and "
        "its ceilings for ages two through five in any other classroom. Unless "
        "this is entered, the model assumes any other classroom."
    )
    definition_period = MONTH
    defined_for = StateCode.CA
    reference = (
        "https://www.law.cornell.edu/regulations/california/5-CCR-18074.2",
        "https://rcscc.adm.dss.ca.gov/index.aspx",
    )

    # Core carries an entry without a formula into later months, but only until
    # another household enters one. Every month without an entry starts blank.
    def formula(person, period, parameters):
        return np.zeros(person.count, dtype=bool)
