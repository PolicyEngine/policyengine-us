"""Wyoming LIEAP's written list of income parts matches the variables' own sums."""

from policyengine_us import CountryTaxBenefitSystem
from policyengine_us.model_api import YEAR
from policyengine_us.variables.gov.states.wy.dfs.lieap.wy_lieap_countable_income import (
    INCOME_PARTS,
)

OTHER_SOURCES = (
    "child_support_expense",
    "financial_assistance",
    "interest_income",
    "medicare_part_b_premium",
    "social_security",
    "tax_exempt_strike_benefits",
    "veterans_benefits",
)


def test_income_parts_match_the_variables():
    system = CountryTaxBenefitSystem()
    income = system.parameters.gov.states.wy.dfs.lieap.income("2027-01-01")
    pending = [*income.earned_sources, *income.unearned_sources, *OTHER_SOURCES]
    expected = {}
    while pending:
        name = pending.pop()
        variable = system.get_variable(name)
        if variable.definition_period == YEAR and isinstance(variable.adds, list):
            assert not variable.subtracts, name
            expected[name] = tuple(variable.adds)
            pending += variable.adds
    # The formula itself lists the kinds of Social Security.
    assert set(expected.pop("social_security")) == {
        "social_security_dependents",
        "social_security_disability",
        "social_security_retirement",
        "social_security_survivors",
    }
    assert INCOME_PARTS == expected
