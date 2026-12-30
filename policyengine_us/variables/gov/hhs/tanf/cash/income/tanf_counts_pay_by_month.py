from policyengine_core.parameters import get_parameter
from policyengine_us.model_api import *
from policyengine_us.tools.parameters import FIRST_MODELED_YEAR
from policyengine_us.variables.gov.usda.snap.income.snap_counts_pay_by_month import (
    entered_pay,
)


def income_from_sources(person, period, parameters, sources):
    """Preserve Core's adds behavior for reforms of the TANF income lists."""
    total = 0
    for name in sources:
        if "." in name:
            # A reform can include a parameter path, even a scale bracket.
            amount = get_parameter(parameters, name)(period.start)
        else:
            population = person.simulation.get_variable_population(name)
            amount = population(name, period)
            if not population.entity.is_person:
                # Each person receives the full value of their group's source.
                amount = population.project(amount)
        total = total + amount
    return total


def income_with_pay_by_month(person, period, parameters, sources, source, entry):
    """Add up a month's income, with entered pay in the month it comes."""
    average = income_from_sources(person, period, parameters, sources)
    by_month = person("tanf_counts_pay_by_month", period.this_year)
    if source not in sources or not np.any(by_month):
        return average
    entered = by_month & entered_pay(person, period.this_year, entry)
    others = income_from_sources(
        person, period, parameters, [name for name in sources if name != source]
    )
    return where(entered, others + person(entry, period), average)


class tanf_counts_pay_by_month(Variable):
    value_type = bool
    entity = Person
    definition_period = YEAR
    label = "Cash aid (TANF) counts this person's pay in the months received"
    documentation = (
        "Enter all twelve months of wages in monthly_employment_income and "
        "unemployment pay in monthly_unemployment_compensation, including zeros. "
        "Enter the year's totals in employment_income and unemployment_compensation. "
        "New Jersey, New Mexico and Ohio count unemployment pay by month. "
        "New Mexico also counts wages by month. Ohio and New York count wages "
        "by month only if the household reports cash aid through is_tanf_enrolled "
        "or receives_tanf in all twelve months. If the agency averages pay, "
        "leave the monthly entries blank."
    )
    reference = (
        # PDF pages 105-106
        "https://nj.gov/humanservices/notices/documents/rules-and-regulations/NJAC%2010_90%20WORK%20FIRST%20NEW%20JERSEY%20PROGRAM.PDF#page=105",
        "https://www.law.cornell.edu/regulations/new-mexico/N-M-Admin-Code-SS-8.102.500.9",
        "https://codes.ohio.gov/ohio-administrative-code/rule-5101:1-23-20",
        "https://www.law.cornell.edu/regulations/new-york/18-NYCRR-352.17",
    )

    def formula(person, period, parameters):
        if period.start.year < FIRST_MODELED_YEAR:
            return person.filled_array(False)
        wages = entered_pay(person, period, "monthly_employment_income")
        benefits = entered_pay(person, period, "monthly_unemployment_compensation")
        if not np.any(wages | benefits):
            return wages

        annual_wages = person("employment_income", period)
        annual_benefits = person("total_unemployment_compensation", period)
        unit = person.spm_unit
        always_paid = person.filled_array(True)
        ever_reported = person.filled_array(False)
        always_reported = person.filled_array(True)
        for month in period.get_subperiods(MONTH):
            pay = where(
                wages,
                person("monthly_employment_income", month),
                annual_wages / MONTHS_IN_YEAR,
            ) + where(
                benefits,
                person("monthly_unemployment_compensation", month),
                annual_benefits / MONTHS_IN_YEAR,
            )
            adult = person("age_in_month", month) >= 18
            always_paid = always_paid & (unit.sum(adult * pay) > 0)
            reported = unit("receives_tanf", month) | unit("is_tanf_enrolled", month)
            ever_reported = ever_reported | reported
            always_reported = always_reported & reported

        # Wages and unemployment pay of one person move together or not at all.
        p = parameters(period).gov.hhs.tanf.cash.income.pay_by_month
        state = person.household("state_code_str", period)
        wage_state = np.isin(state, p.wages) | (
            np.isin(state, p.wages_of_recipients) & always_reported
        )
        benefit_state = np.isin(state, p.unemployment_compensation)
        wages_fit = (annual_wages == 0) | (wages & wage_state)
        benefits_fit = (annual_benefits == 0) | (benefits & benefit_state)
        # Work-study pay and SSI still go by the year.
        participant = person("is_federal_work_study_participant", period)
        on_ssi = unit.any(person("is_ssi_aged_blind_disabled", period))
        # A new grant would stop SNAP counting monthly pay in these homes.
        snap_goes_first = always_paid & ~ever_reported
        return (
            (wages | benefits)
            & wages_fit
            & benefits_fit
            & ~participant
            & ~on_ssi
            & ~snap_goes_first
        )
