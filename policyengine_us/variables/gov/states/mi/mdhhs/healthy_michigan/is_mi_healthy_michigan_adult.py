from policyengine_us.model_api import *


class is_mi_healthy_michigan_adult(Variable):
    value_type = bool
    entity = Person
    label = "Michigan Healthy Michigan Plan adult"
    definition_period = YEAR
    defined_for = StateCode.MI
    reference = (
        "https://dhhs.michigan.gov/olmweb/ex/BP/Mobile/BEM/BEM%20Mobile.pdf",
        "https://www.legislature.mi.gov/documents/2017-2018/publicact/htm/2018-PA-0208.htm",
        "https://legislature.mi.gov/Laws/MCL?objectName=mcl-400-105d",
    )

    def formula(person, period, parameters):
        category = person("medicaid_category", period)
        # MCL 400.105d(1)(a) also requires Medicaid eligibility, including
        # meeting the citizenship provisions of 42 CFR 435.406.
        return (category == category.possible_values.ADULT) & person(
            "is_medicaid_eligible", period
        )
