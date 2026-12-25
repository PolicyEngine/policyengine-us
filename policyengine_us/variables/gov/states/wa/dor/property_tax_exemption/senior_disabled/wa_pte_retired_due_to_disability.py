from policyengine_us.model_api import *


def _filing_year_reports(person, year):
    # Initial SSDI inputs are exposed through the reported holder. Later
    # overrides are stored directly on the public variable.
    simulation = person.simulation
    names = ("social_security_disability", "social_security_disability_reported")
    if not any(
        year in person.get_holder(name).get_input_periods(simulation.branch_name)
        for name in names
    ):
        return False

    # Core fills omitted rows with zero. Only an entered zero rules out
    # receipt. Direct array inputs cover everyone, including zeroes.
    situation = (
        getattr(simulation, "situation_input", None)
        or getattr(simulation, "_ltss_builder_input", None)
        or {}
    )
    people = situation.get("people", {})
    if not people or person.count % len(people):
        return True

    def supplied(values):
        if isinstance(values, dict):
            return values.get(str(year), values.get(year.start.year)) is not None
        return values is not None and str(
            getattr(simulation, "_ltss_builder_default_period", None)
        ) == str(year)

    reported = [
        any(supplied(inputs.get(name)) for name in names) for inputs in people.values()
    ]
    if not any(reported) or all(reported):
        return True
    # Axes repeat the same people in order.
    return np.tile(reported, person.count // len(people))


class wa_pte_retired_due_to_disability(Variable):
    value_type = bool
    entity = Person
    label = "Retired from regular gainful employment by reason of disability for the Washington senior and disabled persons property tax exemption"
    documentation = (
        "At the time of filing, retired from regular gainful employment by "
        "reason of a disability as defined in RCW 84.36.383 (42 U.S.C. "
        "423(d)(1)(A): unable to engage in any substantial gainful activity "
        "because of a medically determinable impairment expected to result in "
        "death or to last at least 12 months). By default a person receiving "
        "Social Security disability insurance benefits qualifies: an award is "
        "the Social Security Administration's finding of disability under that "
        "same definition. Use benefits reported for the preceding filing "
        "year, falling back to the collection year if omitted. "
        "Set this to override the default, for example for a "
        "person disabled under the definition who receives no award."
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
        filing_year = period.last_year
        reported = _filing_year_reports(person, filing_year)
        if isinstance(reported, bool):
            benefit_year = filing_year if reported else period
            return person("social_security_disability", benefit_year) > 0
        filing_benefits = person("social_security_disability", filing_year)
        benefits = person("social_security_disability", period)
        return where(reported, filing_benefits, benefits) > 0
