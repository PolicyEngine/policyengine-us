from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.unemployment_insurance_benefit_year_start_day import (
    read_at_benefit_year_start,
)


class ia_ui_weekly_benefit_amount(Variable):
    value_type = float
    entity = Person
    label = "Iowa UI weekly benefit amount"
    unit = USD
    definition_period = YEAR
    defined_for = "ia_ui_monetarily_eligible"
    reference = ("https://www.legis.iowa.gov/docs/code/2026/96.3.pdf",)

    def formula(person, period, parameters):
        dependents = person("ia_ui_dependents", period)
        high = person("ia_ui_high_quarter_wages", period)

        def amount(tree):
            p = tree.gov.states.ia.iwd.unemployment_insurance.wba
            return bounded_amount(high, dependents, p)

        return read_at_benefit_year_start(person, period, parameters, amount)


def bounded_amount(high, dependents, p):
    divisor = where(
        dependents == 0,
        p.divisor.zero,
        where(
            dependents == 1,
            p.divisor.one,
            where(
                dependents == 2,
                p.divisor.two,
                where(dependents == 3, p.divisor.three, p.divisor.four),
            ),
        ),
    )
    minimum = where(
        dependents == 0,
        p.minimum.zero,
        where(
            dependents == 1,
            p.minimum.one,
            where(
                dependents == 2,
                p.minimum.two,
                where(dependents == 3, p.minimum.three, p.minimum.four),
            ),
        ),
    )
    maximum = where(
        dependents == 0,
        p.maximum.zero,
        where(
            dependents == 1,
            p.maximum.one,
            where(
                dependents == 2,
                p.maximum.two,
                where(dependents == 3, p.maximum.three, p.maximum.four),
            ),
        ),
    )
    # §96.3(4)(b) rounds only the maximum WBA down to a whole dollar.
    # Flooring the WBA itself is inferred: every IWD minimum equals
    # floor(high-quarter minimum / divisor), e.g. $2,140 / 21 = $101.90
    # -> $101.
    return clip(np.floor(high / divisor), minimum, maximum)
