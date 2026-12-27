from policyengine_us.model_api import *


class snap_earned_income_person(Variable):
    value_type = float
    entity = Person
    definition_period = MONTH
    label = "SNAP earned income per person"
    documentation = (
        "Each person's monthly wages that count for SNAP: none for a pupil whose "
        "earnings are excluded, and otherwise all but Federal Work-Study pay. "
        "Self-employment income is added in snap_earned_income."
    )
    reference = (
        "https://www.ecfr.gov/current/title-7/section-273.9#p-273.9(b)(1)",
        # "Earned income from work study programs that are funded under section 20
        # U.S.C. 1087uu of the Higher Education Act is excluded."
        "https://www.ecfr.gov/current/title-7/section-273.9#p-273.9(b)(1)(vi)",
        "https://www.ecfr.gov/current/title-7/section-273.9#p-273.9(c)(3)(ii)(A)",
        "https://www.ecfr.gov/current/title-7/section-273.9#p-273.9(c)(7)",
    )
    unit = USD

    def formula(person, period, parameters):
        sources = parameters(period).gov.usda.snap.income.sources.earned
        earned = add(person, period, sources)
        wages = max_(person("employment_income", period), 0)
        work_study_pay = min_(max_(person("federal_work_study_pay", period), 0), wages)
        excluded_child = person("snap_excluded_child_earner", period)
        return (earned - work_study_pay) * ~excluded_child
