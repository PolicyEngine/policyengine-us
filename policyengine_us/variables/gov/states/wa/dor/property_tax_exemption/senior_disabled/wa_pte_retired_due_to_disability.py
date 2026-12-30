from policyengine_us.model_api import *


class wa_pte_retired_due_to_disability(Variable):
    value_type = bool
    entity = Person
    label = "Retired from regular gainful employment by reason of disability for the Washington senior and disabled persons property tax exemption"
    documentation = (
        "At the time of filing, retired from regular gainful employment by "
        "reason of a disability as defined in RCW 84.36.383 (42 U.S.C. "
        "423(d)(1)(A): unable to engage in any substantial gainful activity "
        "because of a medically determinable impairment expected to result in "
        "death or to last at least 12 months). Enter retirement status to "
        "override the estimate based on Social Security disability benefits. "
        "Enter both years, including zero, if benefits began or ended between "
        "the filing and collection years. The bill estimate uses collection-year "
        "benefits unless anyone in the simulation reports filing-year benefits. "
        "Then a blank filing year counts as zero for everyone else. For example, "
        "a King County owner reporting only collection-year benefits may get "
        "$3,600 alone but $0 alongside a family reporting the filing year."
    )
    definition_period = YEAR
    reference = (
        # RCW 84.36.381(3)(a)(i)
        "https://app.leg.wa.gov/RCW/default.aspx?cite=84.36.381",
        # RCW 84.36.383(6)
        "https://app.leg.wa.gov/RCW/default.aspx?cite=84.36.383",
        # WAC 458-16A-130
        "https://app.leg.wa.gov/WAC/default.aspx?cite=458-16A-130",
    )

    def formula(person, period, parameters):
        benefits = person("social_security_disability", period)
        simulation = person.simulation
        # Initial SSDI entries are exposed through the reported source.
        # Later overrides are inputs on the public benefit itself.
        reported = simulation.get_holder("social_security_disability_reported")
        if has_input_for_period(
            simulation, "social_security_disability", period.last_year
        ) or period.last_year in reported.get_input_periods(simulation.branch_name):
            benefits = person("social_security_disability", period.last_year)
        return benefits > 0
