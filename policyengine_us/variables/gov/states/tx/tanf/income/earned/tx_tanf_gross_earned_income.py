from policyengine_us.model_api import *


def monthly_income(person, period, sources):
    """A person's monthly income from `sources`, in 64-bit.

    A twelfth of a yearly amount loses a fraction of a cent in 32-bit, which can
    carry a family over a limit or keep it at one. Read each yearly amount to the
    cent instead.
    """
    yearly = np.zeros(person.count, dtype=np.float64)
    for source in sources:
        amount = person(source, period.this_year)
        yearly = yearly + np.round(amount.astype(np.float64), 2)
    return yearly / MONTHS_IN_YEAR


def counted_income(person, period, sources):
    """The same without "all income of Supplemental Security Income recipients", which
    § 372.404(17) excludes."""
    receives_ssi = person("receives_ssi", period) | (person("ssi", period) > 0)
    return where(receives_ssi, 0, monthly_income(person, period, sources))


def income_not_counted(person, period, parameters):
    """Adults disqualified by immigration status, in a home without unsettled income.

    The income of a parent is in tx_tanf_applied_income, and § 372.403 does not list
    other relatives. An adult who may be either has at most one person's budgetary
    needs, so nothing would be left of a parent's income either.
    """
    minor_age = parameters(period).gov.states.tx.tanf.age_threshold.minor_child
    other_adult = (
        ~person("is_citizen_or_legal_immigrant", period.this_year)
        & ~person("tx_tanf_age_eligible_child", period)
        & (person("age_in_month", period) >= minor_age)
    )
    return (
        person("tx_tanf_immigration_disqualified_parent", period)
        | person("tx_tanf_immigration_disqualified_non_parent", period)
        | other_adult
    )


class tx_tanf_gross_earned_income(Variable):
    value_type = float
    entity = Person
    label = "Texas TANF gross earned income"
    documentation = (
        "Earnings before deductions. Zero for a person who receives SSI, for a "
        "parent disqualified by immigration status, whose earnings are in "
        "tx_tanf_applied_income, and for any other adult with such a status. In a "
        "home with tx_tanf_has_unsettled_income, everyone's earnings."
    )
    unit = USD
    definition_period = MONTH
    reference = (
        "https://www.hhs.texas.gov/handbooks/texas-works-handbook/a-1340-income-limits",
        "https://www.law.cornell.edu/regulations/texas/1-TAC-372-601",
        "https://www.law.cornell.edu/regulations/texas/1-Tex-Admin-Code-SS-372-403",
        "https://www.law.cornell.edu/regulations/texas/1-Tex-Admin-Code-SS-372-404",
    )
    defined_for = StateCode.TX

    def __init__(self, baseline_variable=None):
        super().__init__(baseline_variable)
        # Keep fractions of a cent through the income limit and the grant.
        self.dtype = np.float64

    def formula(person, period, parameters):
        sources = parameters(period).gov.states.tx.tanf.income.sources.earned
        not_counted = income_not_counted(person, period, parameters)
        return where(
            person.spm_unit("tx_tanf_has_unsettled_income", period),
            monthly_income(person, period, sources),
            where(not_counted, 0, counted_income(person, period, sources)),
        )
