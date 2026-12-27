from policyengine_us.model_api import *

# Earned sources a federal work-study participant keeps counting. The work-study
# pay is educational assistance, excluded by 7 CFR 273.9(c)(3), but profit from
# the participant's own farm isn't.
FARM_PROFIT = "snap_farm_operations_income"
COUNTED_FOR_WORK_STUDY = [FARM_PROFIT]


def counted_earned_sources(person, period, parameters):
    """Each person's counted monthly income from each earned source, by source.

    All earnings are excluded for a pupil whose age and household qualify under
    7 CFR 273.9(c)(7). A work-study participant's wages are excluded too, as the
    model can't tell work-study pay from other wages, but their farm profit
    counts.
    """
    sources = parameters(period).gov.usda.snap.income.sources.earned
    countable = person("snap_countable_earner", period)
    excluded_child = person("snap_excluded_child_earner", period)
    return {
        source: add(person, period, [source])
        * (~excluded_child if source in COUNTED_FOR_WORK_STUDY else countable)
        for source in sources
    }


class snap_earned_income_person(Variable):
    value_type = float
    entity = Person
    definition_period = MONTH
    label = "SNAP earned income per person"
    documentation = (
        "Each person's monthly earned income, before their counted share is "
        "applied and the household's farm losses are taken off its farm profit"
    )
    reference = (
        "https://www.ecfr.gov/current/title-7/section-273.9#p-273.9(b)(1)",
        "https://www.ecfr.gov/current/title-7/section-273.9#p-273.9(c)(3)",
        "https://www.ecfr.gov/current/title-7/section-273.9#p-273.9(c)(7)",
    )
    unit = USD

    def formula(person, period, parameters):
        return sum(counted_earned_sources(person, period, parameters).values())
