from policyengine_us.model_api import *


class il_tanf_adult_in_filing_unit(Variable):
    value_type = bool
    entity = Person
    definition_period = MONTH
    label = "Adult in the Illinois TANF filing unit before payment exclusions"
    reference = (
        "https://www.dhs.state.il.us/page.aspx?item=13484",  # PM 04-01-02-a
        "https://www.dhs.state.il.us/page.aspx?item=13494",  # PM 04-01-04
        "https://www.dhs.state.il.us/page.aspx?item=13502",  # PM 04-01-06
        "https://www.dhs.state.il.us/page.aspx?item=13504",  # PM 04-01-07
        "https://www.dhs.state.il.us/page.aspx?item=13506",  # PM 04-01-07-a
    )
    defined_for = StateCode.IL

    def formula(person, period, parameters):
        child = person("il_tanf_eligible_child", period)
        # A pregnant foster child neither opens a pregnancy case nor joins one.
        # Nor does a minor parent whose own case the model doesn't build.
        excluded = person("il_tanf_excluded_foster_child", period) | person(
            "il_tanf_excluded_minor_parent", period
        )
        pregnant_adult = person("is_pregnant", period) & ~child & ~excluded
        # A child on SSI can still qualify the adults for a case.
        qualifying_child = child & person(
            "il_tanf_immigration_status_eligible_person", period
        )
        pregnancy_only = person.spm_unit.any(pregnant_adult) & ~person.spm_unit.any(
            qualifying_child
        )
        # Only the pregnant applicant and her co-resident spouse belong
        # in a pregnancy-only case, even if a parent claims her on a return.
        adult = where(
            pregnancy_only,
            person.marital_unit.any(pregnant_adult),
            person("is_tax_unit_head_or_spouse", period),
        )
        return adult & ~excluded
