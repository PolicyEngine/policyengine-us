from policyengine_core.periods import period as to_period
from policyengine_us.model_api import *


def record_missing_survey_ages(situation, default_period):
    """Record which people omitted age before Core fills a partial age array."""
    people = situation.get("people", {})
    if not isinstance(people, dict) or any(
        not isinstance(inputs, dict) for inputs in people.values()
    ):
        return

    supplied = {}
    for name, inputs in people.items():
        ages = inputs.get("age")
        if not isinstance(ages, dict):
            ages = {default_period: ages}
        for year, age in ages.items():
            if age is not None and year is not None:
                try:
                    age_period = to_period(year)
                except ValueError:
                    # Core reports invalid periods when it parses the input.
                    continue
                supplied.setdefault(str(age_period), set()).add(name)

    for name, inputs in people.items():
        missing = {year: True for year, names in supplied.items() if name not in names}
        if missing:
            inputs.setdefault("census_survey_age_missing", missing)


class census_survey_age_missing(Variable):
    value_type = bool
    entity = Person
    label = "Age omitted from a partial Census survey-year age input"
    definition_period = YEAR
    documentation = (
        "Whether this person's age was omitted when other people supplied "
        "their age for this year. The situation builder records omissions "
        "before it fills the age array with default values."
    )

    def formula(person, period, parameters):
        # Omissions are specific to the survey year.
        return person.filled_array(False)
