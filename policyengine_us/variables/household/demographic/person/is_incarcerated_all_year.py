from policyengine_us.model_api import *


class is_incarcerated_all_year(Variable):
    value_type = bool
    entity = Person
    label = "Incarcerated all year, other than pending the disposition of charges"
    documentation = (
        "Whether this person is incarcerated in every month of the year and "
        "in none of them only pending the disposition of charges. 42 U.S.C. "
        "18032(f)(1)(B) bars Exchange enrollment for an individual who 'is "
        "incarcerated, other than incarceration pending the disposition of "
        "charges'. Release opens a special enrollment period (45 CFR "
        "155.420(d)(3)), so a person incarcerated for only part of the year "
        "is not counted here."
    )
    definition_period = YEAR
    reference = (
        "https://uscode.house.gov/us/usc/t42/s18032/#f-1-B",
        "https://www.ecfr.gov/current/title-45/section-155.305#p-155.305(a)(2)",
        "https://www.ecfr.gov/current/title-45/section-155.420#p-155.420(d)(3)",
    )

    def formula(person, period, parameters):
        result = True
        for month in period.get_subperiods(MONTH):
            result = (
                result
                & person("is_incarcerated", month)
                & ~person("is_incarcerated_pending_charges", month)
            )
        return result
