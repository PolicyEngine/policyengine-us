from policyengine_us.model_api import *
from policyengine_us.variables.gov.ssa.ssi.eligibility.resources.deemed._ssi_spouses import (
    _ssi_spouse_index,
)


class pa_ssp_spouse_is_individual(Variable):
    value_type = bool
    entity = Person
    label = "Spouse counts as an individual because of a Pennsylvania care home"
    definition_period = MONTH
    defined_for = StateCode.PA
    reference = (
        # POMS SI 01415.058 K.2.b NOTE
        "https://secure.ssa.gov/poms.nsf/lnx/0501415058#k2b",
        # POMS SI PHI01415.010, Appendix I, note 2
        "https://secure.ssa.gov/apps10/poms.nsf/lnx/0501415010PHI",
        # POMS SI 00501.154 A.1 and B; SI 00835.790 A.2
        "https://secure.ssa.gov/poms.nsf/lnx/0500501154",
        "https://secure.ssa.gov/poms.nsf/lnx/0500835790",
        "https://www.ecfr.gov/current/title-42/section-435.602#p-435.602(a)(2)(iii)",
    )
    documentation = """
    Whether SSA and Medicaid regard a married person as an individual because
    either spouse lives in a personal care home, or exactly one of them lives in
    a domiciliary care home. This starts in the month after the move. A couple
    that lives in a domiciliary care home together stays a couple.
    A personal care home counts as in pa_ssp_personal_care_separation, which pa_ssp
    and ssi read: without an entry for the month before, a resident counts as
    living there already. For a domiciliary care home only January does, because a
    run for one year doesn't show the December before it. Any other month without
    an entry counts as no care home. A person in a Medicaid facility has rules of
    their own and is left out.
    """

    def formula(person, period, parameters):
        spouse = _ssi_spouse_index(person, period.this_year)
        other = np.maximum(spouse, 0)
        current = person("pa_ssp_care_home", period)
        earlier = person("pa_ssp_care_home", period.last_month)
        homes = current.possible_values
        # A run for one year doesn't show the December before it.
        unknown = (period.start.month == 1) & (earlier == homes.UNKNOWN)

        def lives_in(home):
            now = current == home
            return now, where(unknown, now, earlier == home)

        apart, were_apart = [
            personal | personal[other] | (domiciliary != domiciliary[other])
            for personal, domiciliary in zip(
                lives_in(homes.PERSONAL_CARE), lives_in(homes.DOMICILIARY_CARE)
            )
        ]
        arrangement = person("pa_ssp_living_arrangement", period)
        in_facility = arrangement == arrangement.possible_values.MEDICAID_INSTITUTION
        separated = person("pa_ssp_personal_care_separation", period)
        split = (spouse >= 0) & apart & were_apart
        return (separated | split) & ~in_facility
