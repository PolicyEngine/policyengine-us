from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.de.dss.poc.de_poc_countable_income import (
    reported,
)
from policyengine_us.variables.gov.usda.snap.income.snap_counts_pay_by_month import (
    entered_pay,
)
from policyengine_us.variables.gov.usda.snap.income.snap_unearned_income_person import (
    monthly_unemployment,
)


def total_or_parts(person, period, total, parts):
    """A yearly total for the month, or its parts if the total reads zero.

    Core stores a zero total for everybody else once one person enters it
    (PolicyEngine/policyengine-core#810).
    """
    amount = person(total, period)
    return where(amount == 0, add(person, period, parts), amount)


def receives_ssi(person, period):
    """55 Pa. Code § 183.53 keeps this person and the income out of the group.

    Reported receipt counts too: the model can work out $0 for a recipient.
    """
    return (person("ssi", period) > 0) | person("receives_ssi", period)


class pa_tanf_gross_unearned_income(Variable):
    value_type = float
    entity = Person
    label = "Pennsylvania TANF gross unearned income"
    unit = USD
    definition_period = MONTH
    defined_for = StateCode.PA
    reference = (
        "https://www.pacodeandbulletin.gov/secure/pacode/data/055/chapter183/chap183toc.html",
        "https://www.law.cornell.edu/regulations/pennsylvania/55-Pa-Code-SS-183-53",
    )

    def formula(person, period, parameters):
        total = person("tanf_gross_unearned_income", period)
        # 55 Pa. Code 183.31: "other pensions and the like".
        pensions = max_(
            0,
            total_or_parts(
                person,
                period,
                "military_retirement_income",
                ["military_retirement_pay", "military_retirement_pay_survivors"],
            ),
        )
        # The total holds a twelfth of the year's unemployment pay. A complete
        # monthly record or an entered first month puts the pay into its months.
        # Yearly wages count in every month, so pay beside them stays averaged.
        year = period.this_year
        earnings = add(person, year, ["employment_income", "self_employment_income"])
        by_month = (earnings == 0) & entered_pay(
            person, year, "monthly_unemployment_compensation"
        )
        unemployment = where(
            by_month,
            person("monthly_unemployment_compensation", period),
            monthly_unemployment(person, period),
        )
        moved = unemployment - person("total_unemployment_compensation", period)
        # An entered total is complete. The move takes away no more than the
        # total holds.
        entered = reported(person, "tanf_gross_unearned_income", period)
        change = max_(pensions + moved, -max_(total, 0))
        return where(receives_ssi(person, period), 0, total + where(entered, 0, change))
