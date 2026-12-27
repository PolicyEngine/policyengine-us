from policyengine_us.model_api import *


class mo_mhf_parent_income_limit(Variable):
    value_type = float
    entity = Person
    label = "Missouri MHF parent income limit"
    unit = "/1"
    definition_period = YEAR
    defined_for = StateCode.MO
    reference = (
        "https://dssmanuals.mo.gov/family-mo-healthnet-magi/1810-000-00/1810-020-00/1810-020-10/",
        "https://dssmanuals.mo.gov/family-mo-healthnet-magi/1805-000-00/1805-030-00/1805-030-20/1805-030-20-20/1805-030-20-20-05/",
        "https://dssmanuals.mo.gov/family-mo-healthnet-magi/magi-appendix-a/",
    )
    documentation = (
        "April income limit as a share of the calendar year's federal poverty "
        "guideline. Missouri changes its table every April 1, so April's figure "
        "holds for most months of each year through 2020. In 2021, April's figure "
        "keeps the five-percent disregard, which moved to the adult expansion "
        "group in July. Use mo_mhf_parent_income_limit_monthly for the limit in a "
        "specific month."
    )

    def formula(person, period, parameters):
        # Missouri changes its table every April 1, so April's limit holds for
        # most months of each year through 2020 ($393 for three people in 2021).
        april = period.first_month.offset(3, "month")
        return person("mo_mhf_parent_income_limit_monthly", april)
