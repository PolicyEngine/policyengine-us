from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.de.dss.poc.de_poc_countable_income import (
    reported,
)


class VACCSPCareAgeGroup(Enum):
    INFANT = "Infant"
    TODDLER = "Toddler"
    TWO_YEAR_OLD = "2 year old"
    PRESCHOOL = "Pre-School"
    SCHOOL_AGE = "School Age"


def first_school_age_year(age_months, age_groups):
    start = next(reversed(age_groups.thresholds), np.inf)
    return (age_months >= start) & (age_months < start + MONTHS_IN_YEAR)


class va_ccsp_care_age_group(Variable):
    value_type = Enum
    possible_values = VACCSPCareAgeGroup
    default_value = VACCSPCareAgeGroup.INFANT
    entity = Person
    definition_period = YEAR
    label = "Virginia CCSP care age group"
    defined_for = StateCode.VA
    reference = "https://ris.dls.virginia.gov/uploads/22VAC40/dibr/VDOE%20Child%20Care%20Program%20Guidance%20Manual%205.3.2023-20240822104447.pdf#page=81"

    def formula(person, period, parameters):
        age_months = person("age", period) * MONTHS_IN_YEAR
        rates = parameters(period).gov.states.va.dss.ccsp.maximum_reimbursement_rate
        return rates.care_age_group.calc(age_months)

    def formula_2023_01_01(person, period, parameters):
        age_months = person("age", period) * MONTHS_IN_YEAR
        rates = parameters(period).gov.states.va.dss.ccsp.maximum_reimbursement_rate
        age_groups = rates.care_age_group
        # From age five, a blank entry means in school, also beside another
        # person's entry.
        in_school = person("is_in_k12_school", period) | ~reported(
            person, "is_in_k12_school", period
        )
        # August 2023 is handled at monthly lookup only.
        if period.start.year == 2023:
            preschool = (
                age_months == next(reversed(age_groups.thresholds), np.inf)
            ) & ~in_school
        else:
            preschool = first_school_age_year(age_months, age_groups) & ~in_school
        return where(
            preschool, VACCSPCareAgeGroup.PRESCHOOL.index, age_groups.calc(age_months)
        )
