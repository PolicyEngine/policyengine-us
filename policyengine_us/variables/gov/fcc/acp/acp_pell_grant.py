from policyengine_us.model_api import *


class acp_pell_grant(Variable):
    value_type = float
    entity = Person
    label = "Pell Grant that counts for the Affordable Connectivity Program"
    documentation = (
        "A Pell Grant qualifies the household in the award year it is for. "
        "Award years run from July 1 to June 30, and the program ended on "
        "June 1, 2024. For 2024, this is therefore the grant for 2023-24 when "
        "pell_grant is entered for 2023. Zero there means that the grant does "
        "not qualify the household. An entry for one person reads as zero for "
        "everyone left out. Without any entry, the grant for 2024-25 "
        "stands in, with the tax at the rates themselves "
        "(pell_grant_worksheet_in_whole_dollars false)."
    )
    definition_period = YEAR
    unit = USD
    reference = (
        "https://uscode.house.gov/us/usc/t47/s1752/#a_6_C",
        "https://www.law.cornell.edu/cfr/text/34/600.2",
        "https://www.fcc.gov/acp",
    )

    def formula(person, period, parameters):
        amount = parameters.gov.fcc.acp.amount
        months = period.get_subperiods(MONTH)
        january, july = amount(months[0]).standard, amount(months[6]).standard
        if july > 0 or january == 0:
            return person("pell_grant", period)
        # The program ended before the year's own award year began in July.
        simulation = person.simulation
        if has_input_for_period(simulation, "pell_grant", period.last_year):
            return person("pell_grant", period.last_year)
        choice = "pell_grant_worksheet_in_whole_dollars"
        if not np.any(person.tax_unit(choice, period)):
            return person("pell_grant", period)
        with temporary_override_branch(
            simulation,
            "acp_pell_grant",
            period,
            {choice: np.zeros(person.tax_unit.count, dtype=bool)},
        ) as branch:
            return branch.calculate("pell_grant", period)
