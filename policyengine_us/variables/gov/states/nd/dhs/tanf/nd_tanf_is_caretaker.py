from policyengine_us.model_api import *


class nd_tanf_is_caretaker(Variable):
    value_type = bool
    entity = Person
    label = "Caretaker for North Dakota TANF"
    documentation = (
        "The head or spouse of a tax unit. Where there is no adult, also a minor "
        "parent who lives with their child, and a pregnant minor who lives alone. "
        "Enter is_mother, is_father or own_children_in_household for a minor "
        "parent: from ages alone, the model takes minors without an adult as a "
        "child-only case. A minor needs approval to live without an adult: see "
        "nd_tanf_minor_caretaker_may_live_apart. "
        "An entry for one person sets everybody without an entry to false, "
        "so enter it for each person in the run."
    )
    definition_period = MONTH
    defined_for = StateCode.ND
    reference = (
        # N.D.A.C. 75-02-01.2-01(6) and -31, PDF pages 3-4, 23-24
        "https://ndlegis.gov/information/acdata/pdf/75-02-01.2.pdf#page=23",
        "https://www.nd.gov/dhs/policymanuals/40019/400_19_110_10.htm",
    )

    def formula(person, period, parameters):
        year = period.this_year
        head_or_spouse = person("is_tax_unit_head_or_spouse", year)
        adult = person("is_adult", year)
        only_minors = ~person.spm_unit.any(head_or_spouse | adult)
        parent = (
            person("is_parent", year)
            | person("is_mother", year)
            | person("is_father", year)
        )
        alone = person.spm_unit("spm_unit_size", year) == 1
        minor_caretaker = where(alone, person("is_pregnant", period), parent)
        return head_or_spouse | (only_minors & minor_caretaker)
