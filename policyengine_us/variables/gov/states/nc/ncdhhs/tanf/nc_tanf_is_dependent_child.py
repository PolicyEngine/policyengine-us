from policyengine_us.model_api import *


class nc_tanf_is_dependent_child(Variable):
    value_type = bool
    entity = Person
    definition_period = MONTH
    quantity_type = STOCK
    set_input = set_input_dispatch_by_period
    label = "North Carolina Work First dependent child"
    reference = (
        "https://www.ncleg.gov/EnactedLegislation/Statutes/PDF/BySection/Chapter_108A/GS_108A-24.pdf#page=1",
        "https://www.ncdhhs.gov/efs-wf-06-2025a2/open#page=12",
        "https://policies.ncdhhs.gov/wp-content/uploads/wf109.pdf#page=1",
    )
    defined_for = StateCode.NC

    def formula(person, period, parameters):
        p = parameters(period).gov.states.nc.ncdhhs.tanf.eligibility
        age = person("monthly_age", period)
        birthday = person("nc_tanf_19th_birthday", period.this_year)
        birthday_known = birthday != np.datetime64("1970-01-01")
        month = np.datetime64(period.start.date, "M")
        eighteenth_birthday_month = birthday.astype("datetime64[M]") - MONTHS_IN_YEAR
        enrolled = person.spm_unit("is_tanf_enrolled", period)
        under_age_limit = where(
            birthday_known,
            (month < eighteenth_birthday_month)
            | ((month == eighteenth_birthday_month) & enrolled),
            age < p.age_limit,
        )
        student = person("nc_tanf_is_student_of_continuation_age", period)
        return under_age_limit | (student & enrolled)
