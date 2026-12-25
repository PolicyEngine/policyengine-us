from policyengine_us.model_api import *


class in_ssp_rcap_excess_income(Variable):
    value_type = float
    entity = Person
    label = "Indiana RCAP monthly income above the facility ceiling"
    definition_period = MONTH
    defined_for = StateCode.IN
    reference = (
        "https://www.in.gov/fssa/ddars/files/RCAP-Provider-Guide.pdf#page=10",
        "https://www.in.gov/fssa/ompp/files/Medicaid_PM_2800.pdf#page=10",
        "https://www.in.gov/fssa/ompp/files/Medicaid_PM_3400.pdf#page=12",
    )
    unit = USD

    def formula_2017_09_07(person, period, parameters):
        p = parameters(period)
        limits = p.gov.states["in"].fssa.ssp.rcap.gross_income_limit
        arrangement = person("in_ssp_living_arrangement", period)
        licensed = arrangement == arrangement.possible_values.LICENSED_RESIDENTIAL
        ceiling = where(licensed, limits.licensed, limits.county_home)

        # Annual inputs arrive as float32. Recover cents before combining
        # sources, then round half a cent up only after monthly conversion.
        year = period.this_year
        earned_sources = p.gov.ssa.ssi.income.sources.earned
        earned = sum(
            max_(_cents(person(source, year)), 0)
            for source in (*earned_sources, "farm_operations_income")
        )
        unearned = max_(_cents(person("ssi_unearned_income", year)), 0)
        monthly = (earned + unearned) / MONTHS_IN_YEAR + _cents(person("ssi", period))
        return max_(np.floor(monthly + 0.5) - _cents(ceiling), 0) / 100


def _cents(amount):
    return np.rint(amount.astype(float) * 100)
