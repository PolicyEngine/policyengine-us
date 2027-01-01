from policyengine_us.model_api import *


class nd_tanf_is_unapproved_minor_caretaker(Variable):
    value_type = bool
    entity = Person
    label = "Minor caretaker without approval to live apart for North Dakota TANF"
    documentation = (
        "A caretaker under 18 without an adult, for whom "
        "nd_tanf_minor_caretaker_may_live_apart isn't entered. By law she gets "
        "nothing if she may not live there. The entries don't tell, so the model "
        "counts her need as a child's. The same holds for a pregnant minor without "
        "a child whose current_pregnancy_month doesn't reach the first month that "
        "the state pays for."
    )
    definition_period = MONTH
    defined_for = StateCode.ND
    reference = (
        "https://ndlegis.gov/information/acdata/pdf/75-02-01.2.pdf#page=24",
        "https://www.nd.gov/dhs/policymanuals/40019/400_19_45_30.htm",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.states.nd.dhs.tanf.pregnancy
        is_caretaker = person("nd_tanf_is_caretaker", period)
        adult = person("is_tax_unit_head_or_spouse", period.this_year)
        allowed = person("nd_tanf_minor_caretaker_may_live_apart", period)
        alone = person.spm_unit("spm_unit_size", period.this_year) == 1
        too_early = person("current_pregnancy_month", period) < p.minimum_month
        return is_caretaker & ~adult & (~allowed | (alone & too_early))
