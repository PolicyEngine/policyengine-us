from policyengine_us.model_api import *


def _age_in_months(person, period, parameters):
    p = parameters(period).gov.states.nh.dhhs.ccap.age_category
    age = where(
        p.use_current_age,
        person("age_in_month", period),
        person("age", period.this_year),
    )
    return age * MONTHS_IN_YEAR


class NHCCAPChildAgeCategory(Enum):
    INFANT = "Infant (0-17 months)"
    TODDLER = "Toddler (18-35 months)"
    PRESCHOOL = "Preschool (36-78 months)"
    SCHOOL_AGE = "School Age (79-155 months)"


def _age_category_index(age_months, p):
    return select(
        [
            age_months < p.infant_max_months,
            age_months < p.toddler_max_months,
            age_months < p.preschool_max_months,
        ],
        [
            NHCCAPChildAgeCategory.INFANT.index,
            NHCCAPChildAgeCategory.TODDLER.index,
            NHCCAPChildAgeCategory.PRESCHOOL.index,
        ],
        default=NHCCAPChildAgeCategory.SCHOOL_AGE.index,
    )


class nh_ccap_child_age_category(Variable):
    value_type = Enum
    entity = Person
    possible_values = NHCCAPChildAgeCategory
    default_value = NHCCAPChildAgeCategory.INFANT
    definition_period = MONTH
    defined_for = StateCode.NH
    label = "New Hampshire Child Care Scholarship Program child age category"
    reference = "https://www.gc.nh.gov/rules/state_agencies/he-c6900.html"

    def formula(person, period, parameters):
        p = parameters(period).gov.states.nh.dhhs.ccap.age_category
        age_months = _age_in_months(person, period, parameters)

        return _age_category_index(age_months, p)
